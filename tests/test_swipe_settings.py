"""U1003: a like and a dislike each do what the settings say, and a phone can be paired so it never removes.

Driven on U990's disposable database with the routing tree cut over, each row's
file on disk and a Trash beside the library's own home, never the live library.
D1 applies."""

from __future__ import annotations

import dataclasses
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone

import pytest

from cratekit.core import config, config_validate
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import answers, deck, marks, phones, plan, rules, service, store
from cratekit.swipe import apply as engine
from tests.cli_drive import drive
from tests.test_genre_favorites import DECLARED, DEEP, _closed
from tests.test_swipe_apply import _answer, _database, _file, _gated, _rows, _sized
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_deck import library as served_library  # noqa: F401 - the deal verbs' library
from tests.test_swipe_plan import _dislike, _hand_made
from tests.test_swipe_plan import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_swipe_plan import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_swipe_plan import cfg as cfg  # noqa: PLC0414
from tests.test_swipe_plan import db as db  # noqa: PLC0414
from tests.test_swipe_plan import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_swipe_plan import library as library  # noqa: PLC0414
from tests.test_swipe_plan import offline as offline  # noqa: PLC0414
from tests.test_swipe_plan import titled as titled  # noqa: PLC0414
from tests.test_swipe_plan import tree as tree  # noqa: PLC0414

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def _set(monkeypatch, cfg, **values):
    """The configuration with the swipe settings given, as every verb reads it."""
    switched = dataclasses.replace(cfg, swipe=dataclasses.replace(cfg.swipe, **values))
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: switched)
    return switched


def _paired(cfg, cap, name="phone") -> str:
    """A phone paired with ``cap``, through the exchange a phone makes."""
    with store.open_store(cfg) as held:
        code, _expires = phones.new_code(held, NOW, cap=cap)
        phone, _token = phones.exchange(held, code, name, NOW)
    return phone


_SENT = iter(range(10_000))


def _send(tmp_path, cfg, *rows: tuple[str, str], phone: str = "phone-a") -> None:
    """A batch of swipes recorded through ``swipe record``, each with its own id, later than the last."""
    sent = []
    for content_id, kind in rows:
        index = next(_SENT)
        sent.append({
            "phone": phone, "id": f"s{index}", "content_id": content_id, "artist": "",
            "title": f"track {content_id}",
            "location": f"{cfg.library.root}/Music/track {content_id}.flac", "kind": kind,
            "phone_time": (NOW + timedelta(seconds=index)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        })
    path = tmp_path / f"batch-{index}.json"
    path.write_text(json.dumps({"version": answers.BATCH_VERSION, "answers": sent}), encoding="utf-8")
    code, out = drive(["swipe", "record", str(path)])
    assert code == int(ExitCode.OK), out


def _apply() -> dict:
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    return out


def _members(cfg, playlist_id: str) -> set[str]:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        return {
            str(one[0]) for one in conn.execute(
                "SELECT ContentID FROM djmdSongPlaylist WHERE PlaylistID = ? "
                "AND COALESCE(rb_local_deleted, 0) = 0", (playlist_id,))
        }


def _recorded(cfg) -> dict[str, tuple[str, ...]]:
    with store.open_store(cfg) as held:
        return dict(store.read_context(held, cfg).playlists)


def _states(cfg) -> dict[str, tuple[str, str]]:
    with store.open_store(cfg) as held:
        return {one.answer.answer_id: (str(one.state), one.reason) for one in store.history(held)}


# The rule, alone


@pytest.mark.parametrize(
    "setting, cap, does",
    [
        (rules.REMOVE, rules.REMOVE, rules.REMOVE),
        (rules.REMOVE, rules.MARK, rules.MARK),
        (rules.MARK, rules.REMOVE, rules.MARK),
        (rules.MARK, rules.MARK, rules.MARK),
        (rules.REMOVE, None, rules.REMOVE),
        (rules.MARK, None, rules.MARK),
    ],
)
def test_the_weaker_of_the_setting_and_the_cap_decides_a_dislike(setting, cap, does):
    assert rules.does(answers.Kind.DISLIKE, rules.Settings(dislike=setting), cap) == does


def test_a_like_goes_in_liked_only_when_the_setting_says_so_and_a_skip_never():
    assert rules.does(answers.Kind.LIKE, rules.Settings(), rules.REMOVE) == rules.LIKE_KEEP
    assert rules.does(answers.Kind.LIKE, rules.Settings(like=rules.LIKE_PLAYLIST), rules.MARK) == (
        rules.LIKE_PLAYLIST
    )
    assert rules.does(answers.Kind.SKIP, rules.Settings(like=rules.LIKE_PLAYLIST), None) == ""


@pytest.mark.parametrize("key, value", [("like", "remove"), ("dislike", "keep"), ("dislike", True)])
def test_a_setting_outside_its_two_values_is_refused(key, value):
    problems = config_validate._validate_swipe({"swipe": {key: value}})
    assert len(problems) == 1 and f"swipe.{key}" in problems[0], problems


def test_the_shipped_values_are_keep_and_remove(cfg):
    assert rules.settings_of(cfg) == rules.Settings(like=rules.LIKE_KEEP, dislike=rules.REMOVE)


# Pairing and the cap


def test_pairing_with_no_cap_refuses_and_a_cap_is_kept_with_the_phone(served_library):  # noqa: F811
    code, out = drive(["swipe", "pair"])
    assert code != int(ExitCode.OK), out
    code, out = drive(["swipe", "pair", "--cap", "mark"])
    assert code == int(ExitCode.OK), out
    with store.open_store(config.load()) as held:
        phone, _token = phones.exchange(held, out["data"]["summary"]["code"], "x", datetime.now(timezone.utc))
        assert store.read_context(held, config.load()).caps == {phone: rules.MARK}
    code, out = drive(["swipe", "phones"])
    assert [item["cap"] for item in out["data"]["items"]] == [rules.MARK], out


def test_phones_changes_a_cap_and_refuses_an_unknown_phone_or_value(served_library):  # noqa: F811
    phone = _paired(config.load(), rules.MARK)
    code, out = drive(["swipe", "phones", "--cap", phone, "remove"])
    assert code == int(ExitCode.OK), out
    assert [item["cap"] for item in out["data"]["items"]] == [rules.REMOVE]
    code, out = drive(["swipe", "phones", "--cap", "phone-none", "mark"])
    assert out["cause"]["reason"] == "swipe-phone-unknown", out
    code, out = drive(["swipe", "phones", "--cap", phone, "delete"])
    assert code != int(ExitCode.OK), out
    with store.open_store(config.load()) as held:
        assert store.read_context(held, config.load()).caps == {phone: rules.REMOVE}


def test_a_phone_paired_before_caps_reads_as_mark(served_library):  # noqa: F811
    cfg = config.load()
    phone = _paired(cfg, rules.REMOVE)
    with store.open_store(cfg) as held:
        held.conn.execute("UPDATE phones SET cap = NULL")
        held.conn.commit()
        assert store.read_context(held, cfg).caps == {phone: rules.MARK}


def test_no_route_changes_a_cap_or_a_setting_and_the_deal_says_what_swipes_do(served_library, tmp_path):  # noqa: F811
    cfg = config.load()
    with store.open_store(cfg) as held:
        code, _expires = phones.new_code(held, NOW, cap=rules.MARK)
    app = service.App(cfg, now=lambda: NOW)
    paired = app.handle("POST", f"{service.PREFIX}/pair", {}, json.dumps({"code": code, "name": "p", "cap": "remove"}).encode())
    assert paired.status == 200, paired.body
    phone, token = paired.json()["phone"], paired.json()["token"]
    contract = json.loads((service.WEB_ROOT / "contract.json").read_text(encoding="utf-8"))
    auth = {"Authorization": f"Bearer {token}"}
    raise_it = json.dumps({"cap": "remove", "like": "playlist", "dislike": "remove",
                           "version": 1, "answers": []}).encode()
    for route in contract["routes"].values():
        path = route["path"].replace("{content_id}", "1")
        for method in ("GET", "POST"):
            app.handle(method, path, auth, raise_it)
            app.handle(method, path + "?cap=remove&dislike=remove", auth, raise_it)
    with store.open_store(cfg) as held:
        assert store.read_context(held, cfg).caps == {phone: rules.MARK}
    assert config.load() == cfg
    dealt = app.handle("GET", f"{service.PREFIX}/deal", auth)
    assert dealt.status == 200, dealt.body
    assert dealt.json()["swipes"] == {"like": rules.LIKE_KEEP, "dislike": rules.MARK}


# The plan: the weaker rule, read when the pass plans


def _context(cfg, phone, cap, **settings) -> rules.Context:
    return rules.Context(settings=rules.Settings(**settings), caps={phone: cap})


def _planned(tree, context, *dislikes):
    return plan.plan_swipe(
        tree.cfg, tree.db, dislikes=dislikes, context=context,
    )


def test_a_phone_capped_mark_under_a_library_set_to_remove_only_marks(tree):
    tree.playlist(DEEP, "Med", "1")
    (one,) = _planned(tree, _context(tree.cfg, "phone-a", rules.MARK), _dislike(tree.cfg, "1")).answers
    assert (one.answer, one.why) == (plan.MARKED, plan.MARKED_WHY)


def test_a_phone_capped_remove_under_a_library_set_to_mark_only_marks(tree):
    tree.playlist(DEEP, "Med", "1")
    context = _context(tree.cfg, "phone-a", rules.REMOVE, dislike=rules.MARK)
    (one,) = _planned(tree, context, _dislike(tree.cfg, "1")).answers
    assert one.answer == plan.MARKED


def test_a_phone_capped_remove_under_a_library_set_to_remove_is_offered(tree):
    tree.playlist(DEEP, "Med", "1")
    (one,) = _planned(tree, _context(tree.cfg, "phone-a", rules.REMOVE), _dislike(tree.cfg, "1")).answers
    assert one.answer == plan.OFFERED


def test_a_gone_or_changed_row_is_answered_before_the_mark(tree):
    tree.playlist(DEEP, "Med", "1")
    context = _context(tree.cfg, "phone-a", rules.MARK)
    (one,) = _planned(tree, context, _dislike(tree.cfg, "1", title="another")).answers
    assert one.answer == plan.LEFT


def test_a_row_in_liked_alone_is_offered_by_a_removing_dislike(tree, db):
    liked = _hand_made(db, "Liked", "1")
    context = rules.Context(playlists={marks.LIKED: (str(liked.ID),)})
    (one,) = _planned(tree, context, _dislike(tree.cfg, "1")).answers
    assert one.answer == plan.OFFERED
    # U1059: recorded or not, a playlist outside the keep folders keeps nothing.
    (unrecorded,) = _planned(tree, rules.Context(), _dislike(tree.cfg, "1")).answers
    assert unrecorded.answer == plan.OFFERED and unrecorded.kept_by == ()


def test_a_cap_lowered_after_an_answer_was_recorded_and_before_it_was_applied_marks(tree, db, tmp_path):
    cfg = tree.cfg
    tree.playlist(DEEP, "Med", "1")
    phone = _paired(cfg, rules.REMOVE)
    with store.open_store(cfg) as held:
        store.record(held, [dataclasses.replace(_dislike(cfg, "1").answer, phone=phone)], now="t")
        history = store.history(held)
        before = engine.plan_apply(cfg, db, declared=DECLARED, registry=tree.registry, records=(),
                                   history=history, context=store.read_context(held, cfg))
        phones.set_cap(held, phone, rules.MARK)
        after = engine.plan_apply(cfg, db, declared=DECLARED, registry=tree.registry, records=(),
                                  history=history, context=store.read_context(held, cfg))
    assert [one.answer for one in before.swiped.answers] == [plan.OFFERED]
    assert [one.answer for one in after.swiped.answers] == [plan.MARKED]
    assert before.digest != after.digest
    assert after.marked.mirror(marks.DISLIKED).adds == ("1",)


# The marks, planned


def _like(cfg, content_id, arrival, kind=answers.Kind.LIKE, state=answers.State.WAITING):
    return _dislike(cfg, content_id, arrival=arrival, kind=kind, state=state)


def test_a_like_after_a_marked_dislike_moves_the_row_from_disliked_to_liked(tree, db):
    cfg = tree.cfg
    disliked = _hand_made(db, "Disliked", "1")
    context = rules.Context(settings=rules.Settings(like=rules.LIKE_PLAYLIST),
                            playlists={marks.DISLIKED: (str(disliked.ID),)})
    marked = dataclasses.replace(
        _dislike(cfg, "1", arrival=1), state=answers.State.KEPT, reason=plan.MARKED_WHY)
    planned = marks.plan_marks(db, history=[marked, _like(cfg, "1", 2)], context=context)
    assert planned.mirror(marks.DISLIKED).removes == ("1",)
    liked = planned.mirror(marks.LIKED)
    assert (liked.playlist_id, liked.adds) == ("", ("1",))
    alone = marks.plan_marks(db, history=[marked], context=context)
    assert alone.mirror(marks.DISLIKED).removes == () and alone.mirror(marks.LIKED) is None


def test_a_dislike_kept_for_another_reason_never_joins_disliked(tree, db):
    kept = dataclasses.replace(_dislike(tree.cfg, "1"), state=answers.State.KEPT,
                               reason=f"{plan.IN_YOURS}: Warmup")
    assert marks.plan_marks(db, history=[kept], context=rules.Context()).mirrors == ()


def test_a_renamed_playlist_is_still_found_and_a_new_one_of_its_name_is_not(tree, db):
    liked = _hand_made(db, "Liked", "2")
    liked.Name = "My likes"
    _hand_made(db, "Liked")
    db.session.commit()
    context = rules.Context(settings=rules.Settings(like=rules.LIKE_PLAYLIST),
                            playlists={marks.LIKED: (str(liked.ID),)})
    planned = marks.plan_marks(db, history=[_like(tree.cfg, "1", 1)], context=context)
    mirror = planned.mirror(marks.LIKED)
    assert (mirror.playlist_id, mirror.adds, mirror.removes) == (str(liked.ID), ("1",), ("2",))


def test_a_missing_playlist_with_rows_to_hold_refuses_by_name(tree, db):
    context = rules.Context(settings=rules.Settings(like=rules.LIKE_PLAYLIST),
                            playlists={marks.LIKED: ("999999",)})
    with pytest.raises(CratekitError) as refused:
        marks.plan_marks(db, history=[_like(tree.cfg, "1", 1)], context=context)
    assert refused.value.cause.reason == marks.MISSING and "Liked" in refused.value.cause.message
    assert marks.plan_marks(db, history=[], context=context).mirrors == ()


# The marked dislike's wait


def test_a_marked_dislike_starts_the_wait_a_kept_dislike_starts(cfg):
    marked = dataclasses.replace(_dislike(cfg, "1"), state=answers.State.KEPT, reason=plan.MARKED_WHY)
    when = deck.instant(marked.answer.phone_time)
    waits = deck.Waits()
    assert deck.order(["1"], [marked], [], phone="phone-a", now=when + timedelta(days=364)) == []
    assert deck.order(["1"], [marked], [], phone="phone-a", now=when + timedelta(days=waits.dislike_kept)) == ["1"]


# The verb, end to end


def test_the_shipped_values_make_no_playlist(tree, db, on, tmp_path, offline):
    cfg = on
    tree.playlist(DEEP, "Med", "1")
    _closed(db)
    _sized(cfg)
    phone = _paired(cfg, rules.REMOVE)
    _send(tmp_path, cfg, ("1", "dislike"), ("2", "like"), phone=phone)
    _apply()
    assert "1" not in _rows(cfg) and _recorded(cfg) == {}


def test_dislike_set_to_mark_removes_nothing_and_fills_disliked(tree, db, on, tmp_path, offline, monkeypatch):
    cfg = _set(monkeypatch, on, dislike=rules.MARK)
    tree.playlist(DEEP, "Med", "1")
    _closed(db)
    _sized(cfg)
    _send(tmp_path, cfg, ("1", "dislike"))
    refused = _gated()
    assert refused["cause"]["detail"]["shown"]["marked"], refused
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert "1" in _rows(cfg) and _file(cfg, "1").exists()
    [disliked] = _recorded(cfg)[marks.DISLIKED]
    assert _members(cfg, disliked) == {"1"}
    assert list(_states(cfg).values()) == [(str(answers.State.KEPT), plan.MARKED_WHY)]
    code, out = drive(["swipe", "apply"])
    assert code == int(ExitCode.OK) and out["outcome"] == "no_op", out


def test_like_set_to_playlist_fills_liked_and_a_later_skip_takes_it_out(
    tree, db, on, tmp_path, offline, monkeypatch
):
    cfg = _set(monkeypatch, on, like=rules.LIKE_PLAYLIST)
    _closed(db)
    _send(tmp_path, cfg, ("1", "like"), ("2", "like"))
    _apply()
    [liked] = _recorded(cfg)[marks.LIKED]
    assert _members(cfg, liked) == {"1", "2"}
    _send(tmp_path, cfg, ("1", "skip"))
    _apply()
    assert _members(cfg, liked) == {"2"} and _recorded(cfg)[marks.LIKED] == (liked,)


def test_a_doubled_liked_playlist_refuses_the_pass_with_the_database_byte_identical(
    tree, db, on, tmp_path, offline, monkeypatch
):
    cfg = _set(monkeypatch, on, like=rules.LIKE_PLAYLIST)
    doubled = [str(_hand_made(db, "Liked").ID) for _ in range(2)]
    _closed(db)
    with store.open_store(cfg) as held:
        for playlist_id in doubled:
            store.record_playlist(held, marks.LIKED, playlist_id, now="t")
    _send(tmp_path, cfg, ("1", "like"))
    before = _database(cfg)
    code, out = drive(["swipe", "apply"])
    assert out["cause"]["reason"] == marks.DOUBLED, out
    assert _database(cfg) == before


def _apply_with(*flags: str) -> dict:
    """``swipe apply`` with flags, answered ``apply`` at its gate."""
    verb = ["swipe", "apply", *flags]
    code, refused = drive(verb)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    gate = refused["cause"]["detail"]["gate"]
    decided, out = drive(["run", "decide", refused["run_id"], gate, "apply", "--actor", "a-person"])
    assert decided == int(ExitCode.OK), out
    code, out = drive(["--run", refused["run_id"], *verb])
    assert code == int(ExitCode.OK), out
    return out


def _drop_playlist(cfg, playlist_id: str) -> None:
    """The playlist and its memberships gone, as a restore of the pass that made it leaves them."""
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("DELETE FROM djmdSongPlaylist WHERE PlaylistID = ?", (playlist_id,))
        conn.execute("DELETE FROM djmdPlaylist WHERE ID = ?", (playlist_id,))
        conn.commit()


def test_a_disliked_playlist_gone_refuses_by_name_and_remake_missing_makes_it_again(
    tree, db, on, tmp_path, offline, monkeypatch
):
    cfg = _set(monkeypatch, on, dislike=rules.MARK)
    tree.playlist(DEEP, "Med", "1", "2")
    _closed(db)
    _sized(cfg)
    _send(tmp_path, cfg, ("1", "dislike"))
    _apply()
    [first] = _recorded(cfg)[marks.DISLIKED]
    _drop_playlist(cfg, first)
    cfg = _set(monkeypatch, on, dislike=rules.REMOVE)
    _send(tmp_path, cfg, ("2", "dislike"))
    before = _database(cfg)
    code, out = drive(["swipe", "apply"])
    assert out["cause"]["reason"] == marks.MISSING and "Disliked" in out["cause"]["message"], out
    assert marks.REMAKE_FLAG in json.dumps(out["cause"]), out
    assert _database(cfg) == before
    _apply_with(marks.REMAKE_FLAG)
    first_again, second = _recorded(cfg)[marks.DISLIKED]
    assert first_again == first and _members(cfg, second) == {"1"}
    assert "2" not in _rows(cfg) and "1" in _rows(cfg)


def test_like_set_back_to_keep_empties_liked(tree, db, on, tmp_path, offline, monkeypatch):
    cfg = _set(monkeypatch, on, like=rules.LIKE_PLAYLIST)
    _closed(db)
    _send(tmp_path, cfg, ("1", "like"))
    refused = _gated()
    rehearsed = refused["cause"]["detail"]["shown"]["rehearsal"]
    assert rehearsed["rehearsed"] is True and rehearsed["liked and disliked added"] == 1, rehearsed
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    [liked] = _recorded(cfg)[marks.LIKED]
    _set(monkeypatch, on, like=rules.LIKE_KEEP)
    _apply()
    assert _members(cfg, liked) == set()


def test_a_liked_row_gone_from_the_collection_joins_nothing(tree, db):
    db.get_content(ID="1").rb_local_deleted = 1
    db.session.commit()
    context = rules.Context(settings=rules.Settings(like=rules.LIKE_PLAYLIST))
    assert marks.plan_marks(db, history=[_like(tree.cfg, "1", 1)], context=context).mirrors == ()


def test_each_marks_commit_is_recorded_on_its_session_for_restore(tree, db, on, tmp_path, offline, monkeypatch):
    """Restore reads each commit off its session: the additions and the departures alike."""
    cfg = _set(monkeypatch, on, like=rules.LIKE_PLAYLIST)
    _closed(db)
    _send(tmp_path, cfg, ("1", "like"))
    _apply()
    _send(tmp_path, cfg, ("1", "skip"))
    _apply()
    code, out = drive(["restore", "list"])
    assert code == int(ExitCode.OK), out
    changes = [
        item.get("change") for item in out["data"]["items"] if item.get("workflow") == marks.WORKFLOW
    ]
    assert len(changes) == 2, out["data"]["items"]
    assert sorted(json.dumps(one, sort_keys=True) for one in changes) == sorted(
        json.dumps(one, sort_keys=True)
        for one in (
            [{"created": 1, "tree": marks.CHANGE_KEY, "updated": 0}],
            [{"created": 0, "tree": marks.CHANGE_KEY, "updated": 1}],
        )
    ), changes


def test_a_mark_that_does_not_read_back_after_its_commit_refuses_by_name(tree, db, monkeypatch):
    """The read back is what stands between a commit that lost a membership and a clean report."""
    from cratekit.core import rb_writer

    context = rules.Context(settings=rules.Settings(like=rules.LIKE_PLAYLIST))
    planned = marks.plan_marks(db, history=[_like(tree.cfg, "1", 1)], context=context)
    monkeypatch.setattr(rb_writer, "add_memberships", lambda _db, _playlist, ids: list(ids))
    monkeypatch.setattr(rb_writer, "commit_guarded", lambda handle, **_kw: handle.session.commit())
    monkeypatch.setattr(marks.session, "assert_gates", _no_gates)
    monkeypatch.setattr(marks.trees, "attached_capture", lambda gates, cfg, db: (None, None))
    monkeypatch.setattr(marks, "_record_marks_commit", lambda *args, **kwargs: None)
    with pytest.raises(CratekitError) as refused:
        marks.apply_marks(tree.cfg, db, planned)
    assert refused.value.cause.reason == "session-committed-unverified"
    assert "Liked" in refused.value.cause.message


class _no_gates:
    def __init__(self, *args, **kwargs):
        pass

    def __enter__(self):
        return None

    def __exit__(self, *exc):
        return False


def test_an_unattended_pass_marks_but_writes_no_liked_or_disliked_and_the_next_attended_does(
    tree, db, on, tmp_path, offline, monkeypatch
):
    cfg = _set(monkeypatch, on, dislike=rules.MARK, like=rules.LIKE_PLAYLIST)
    tree.playlist(DEEP, "Med", "1")
    _closed(db)
    _sized(cfg)
    _send(tmp_path, cfg, ("1", "dislike"), ("2", "like"))
    before = _database(cfg)
    _apply_with("--unattended")
    assert _database(cfg) == before and _recorded(cfg) == {}
    assert sorted(_states(cfg).values())[0] == (str(answers.State.KEPT), plan.MARKED_WHY)
    _apply()
    [disliked], [liked] = _recorded(cfg)[marks.DISLIKED], _recorded(cfg)[marks.LIKED]
    assert _members(cfg, disliked) == {"1"} and _members(cfg, liked) == {"2"}
