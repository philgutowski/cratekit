"""U1152: ``crate playlist add --order FILE`` places the rows in a playing order
file's order, so a set filled in over two passes reads in play order.

On a disposable database with made up playlist and track names, beside
``tests/test_playlist_add.py``'s fixtures. A plan that moves a track already
there is a change under the rehearsal rule and is refused without an equal
rehearsal; a plan that only appends keeps the U1142 exemption. D1 applies:
nothing here writes a tempo, a BPM or a grid."""

from __future__ import annotations

import pytest

from cratekit.core import rb_writer
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import playlist_add_cli
from cratekit.write import playlist_add
from tests.cli_drive import drive
from tests.test_playlist_add import (
    VERB,
    WARMUP,
    _answered,
    _asked,
    _codes,
    _everything,
    _gap,
    _order,
    _places,
    _query,
    _refused,
    _rows_file,
    _rows_of,
    _run,
    _said,
)
from tests.test_playlist_add import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_playlist_add import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_playlist_add import cfg as cfg  # noqa: PLC0414
from tests.test_playlist_add import db as db  # noqa: PLC0414
from tests.test_playlist_add import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_playlist_add import hand as hand  # noqa: PLC0414
from tests.test_playlist_add import library as library  # noqa: PLC0414
from tests.test_playlist_add import tree as tree  # noqa: PLC0414


def _order_file(tmp_path, *rows: str) -> str:
    path = tmp_path / "order.txt"
    path.write_text("# the set, in play order\n" + "\n".join(rows) + "\n")
    return str(path)


def _plan(cfg, ids, order=None, **kwargs):
    from cratekit.favorites import spine

    with spine.handle(cfg) as handle:
        return playlist_add.plan(cfg, handle, playlist=WARMUP, ids=ids, order=order, **kwargs)


def _rehearsed(verb: list[str]) -> None:
    code, rehearsed = drive([*verb, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    assert playlist_add_cli.REHEARSED in _codes(rehearsed)


# The placing, a pure rule


def test_every_named_row_takes_the_named_places_in_the_files_order_and_the_rest_keep_theirs():
    placed, ignored = playlist_add.placement(["1", "u", "2", "3"], ["4"], ["1", "4", "2", "3", "9"])
    assert placed == ["1", "u", "4", "2", "3"] and ignored == ("9",)
    # A row the file does not name keeps its place; named rows fill the named places.
    assert playlist_add.placement(["1", "2"], ["4", "5"], ["5", "1"]) == (["5", "2", "4", "1"], ())
    # A file that agrees with the playlist and puts the adds last moves nothing.
    assert playlist_add.placement(["1", "2"], ["4"], ["1", "2", "4"]) == (["1", "2", "4"], ())


# Through the verb


def test_two_rows_inserted_mid_playlist_land_at_the_order_files_places_after_a_rehearsal(
        hand, cfg, tmp_path):
    content = _query(cfg, "SELECT * FROM djmdContent ORDER BY ID")
    verb = [*VERB, WARMUP, "--rows", _rows_file(tmp_path, "5", "4"),
            "--order", _order_file(tmp_path, "4", "1", "5", "2")]
    refused = _asked(verb)
    shown = refused["cause"]["detail"]["shown"]
    # Each of Warmup's two tracks moves a place: two changes, so a rehearsal is owed.
    assert shown["plan writes"] == {"adds": 2, "changes": 2}
    assert shown["rehearsal_verdict"]["verdict"] == "none"
    assert shown["made"].startswith("no, each track goes at the place the order file gives")
    assert shown["tracks in order"][0].startswith("1. track 4")
    assert shown["tracks in order"][1].startswith("3. track 5")
    moved = shown["moved"]
    assert [one.split(" ", 1)[0] for one in moved] == ["2.", "4."]
    assert moved[0].endswith("(row 1), from place 1") and moved[1].endswith("(row 2), from place 2")
    items = playlist_add.payload(_plan(cfg, ("5", "4"), order=("4", "1", "5", "2")))["items"]
    assert [(one["action"], one["row"], one["position"]) for one in items] == [
        ("add", "4", 1), ("move", "1", 2), ("add", "5", 3), ("move", "2", 4)]
    before = _everything(cfg)
    code, failed = _answered(refused, verb)
    assert failed["cause"]["reason"] == "rehearsal-required", failed
    assert _everything(cfg) == before

    _rehearsed(verb)
    assert _everything(cfg) == before
    refused = _asked(verb)
    assert refused["cause"]["detail"]["shown"]["rehearsal_verdict"]["verdict"] == "equal"
    code, acted = _answered(refused, verb)
    assert code == int(ExitCode.OK), acted
    assert _order(cfg, hand) == ["4", "1", "5", "2"]
    assert _places(cfg, hand) == [1, 2, 3, 4]
    assert _query(cfg, "SELECT * FROM djmdContent ORDER BY ID") == content
    assert "moved 2 track(s) already there" in _said(acted, playlist_add_cli.ADDED)


def test_a_rehearsal_of_another_order_is_not_equal_and_the_gate_refuses(hand, cfg, tmp_path):
    rows = _rows_file(tmp_path, "4")
    first = [*VERB, WARMUP, "--rows", rows, "--order", _order_file(tmp_path, "4", "1", "2")]
    _rehearsed(first)
    other = tmp_path / "other.txt"
    other.write_text("1\n4\n2\n")
    second = [*VERB, WARMUP, "--rows", rows, "--order", str(other)]
    refused = _asked(second)
    assert refused["cause"]["detail"]["shown"]["rehearsal_verdict"]["verdict"] == "none"
    before = _everything(cfg)
    code, failed = _answered(refused, second)
    assert failed["cause"]["reason"] == "rehearsal-required", failed
    assert _everything(cfg) == before


@pytest.mark.rehearsal_unproven
def test_an_order_that_only_appends_keeps_the_small_add_exemption(hand, cfg, tmp_path):
    held = _rows_of(cfg, hand)
    verb = [*VERB, WARMUP, "4", "--order", _order_file(tmp_path, "1", "2", "4")]
    refused = _asked(verb)
    shown = refused["cause"]["detail"]["shown"]
    assert shown["plan writes"] == {"adds": 1, "changes": 0}
    assert shown["rehearsal_verdict"]["verdict"] == "skipped"
    assert "moved" not in shown
    code, acted = _answered(refused, verb)
    assert code == int(ExitCode.OK), acted
    assert _order(cfg, hand) == ["1", "2", "4"] and _places(cfg, hand) == [1, 2, 3]
    # The two held memberships byte for byte.
    assert [row for row in _rows_of(cfg, hand)[1:] if str(row[2]) in ("1", "2")] == held[1:]


def test_an_order_row_on_neither_the_playlist_nor_the_rows_is_ignored_and_named(
        hand, cfg, tmp_path):
    verb = [*VERB, WARMUP, "4", "--order", _order_file(tmp_path, "1", "77", "2", "4")]
    refused = _asked(verb)
    shown = refused["cause"]["detail"]["shown"]
    assert shown["order file rows ignored"] == ["77"]
    code, acted = _answered(refused, verb)
    assert code == int(ExitCode.OK), acted
    assert "77" in _said(acted, playlist_add_cli.IGNORED)
    assert _order(cfg, hand) == ["1", "2", "4"]


def test_rows_already_there_out_of_the_files_order_are_moved_into_it(hand, cfg, tmp_path):
    verb = [*VERB, WARMUP, "--rows", _rows_file(tmp_path, "2", "1"),
            "--order", _order_file(tmp_path, "2", "1")]
    _rehearsed(verb)
    code, acted = _answered(_asked(verb), verb)
    assert code == int(ExitCode.OK), acted
    assert _order(cfg, hand) == ["2", "1"] and _places(cfg, hand) == [1, 2]
    # Asked again, nothing moves, so nothing is written or asked.
    before = _everything(cfg)
    code, again = drive(verb)
    assert code == int(ExitCode.OK), again
    assert playlist_add_cli.NOTHING in _codes(again)
    assert _everything(cfg) == before


def test_a_gapped_playlist_reads_one_to_n_after_an_ordered_write(hand, cfg, tmp_path):
    _gap(cfg, hand)
    _run(cfg, "UPDATE djmdSongPlaylist SET TrackNo = 7 WHERE PlaylistID = ? AND ContentID = '1'",
         hand)
    verb = [*VERB, WARMUP, "--rows", _rows_file(tmp_path, "4", "5"),
            "--order", _order_file(tmp_path, "2", "4", "1", "5")]
    _rehearsed(verb)
    code, acted = _answered(_asked(verb), verb)
    assert code == int(ExitCode.OK), acted
    assert _order(cfg, hand) == ["2", "4", "1", "5"]
    assert _places(cfg, hand) == [1, 2, 3, 4]


def test_with_no_order_file_the_plan_is_todays_append(hand, cfg):
    planned = _plan(cfg, ("4",))
    assert set(planned.identity()) == {
        "kind", "playlist", "parent", "new", "adds", "already", "held", "gaps"}
    assert planned.moves == () and planned.ignored == ()
    assert "moved" not in playlist_add.payload(planned)["totals"]
    assert playlist_add.facts(planned)["made"] == "no, the tracks go after its last track"


def test_the_digest_covers_the_places_the_order_file_gives(hand, cfg):
    one = _plan(cfg, ("4",), order=("4", "1", "2"))
    two = _plan(cfg, ("4",), order=("1", "4", "2"))
    plain = _plan(cfg, ("4",))
    assert len({one.digest, two.digest, plain.digest}) == 3
    assert [one.position for one in one.adds] == [1] and [one.position for one in two.adds] == [2]


def test_classify_counts_each_moved_track_once_beside_the_gaps(hand, cfg):
    _gap(cfg, hand)
    planned = _plan(cfg, ("4",), order=("4", "1", "2"))
    classified = playlist_add_cli.classify(planned)
    # Track 1 moves from place 1 to 2; track 2, numbered 3 in a gap, from place 2 to 3,
    # which the gap's closing up names too: two rows, each counted once.
    assert classified.counts() == {"adds": 1, "changes": 2}
    assert len(set(classified.changed)) == 2


# The refusals


def test_an_order_file_with_new_a_row_named_twice_or_no_row_refuses(hand, cfg, tmp_path):
    order = _order_file(tmp_path, "1")
    _refused([*VERB, "--new", "Fresh", "--beside", WARMUP, "4", "--order", order],
             playlist_add.INVALID, cfg)
    twice = tmp_path / "twice.txt"
    twice.write_text("1\n4\n1\n")
    _refused([*VERB, WARMUP, "4", "--order", str(twice)], playlist_add.INVALID, cfg)
    empty = tmp_path / "empty.txt"
    empty.write_text("# nothing\n\n")
    envelope = _refused([*VERB, WARMUP, "4", "--order", str(empty)], playlist_add.INVALID, cfg)
    assert "order" in envelope["cause"]["message"]


def _held_twice(cfg, playlist_id: str) -> None:
    """Track 1 a second time on Warmup, at place 3, as a hand edit in rekordbox could leave it."""
    columns = [row[1] for row in _query(cfg, "PRAGMA table_info(djmdSongPlaylist)")]
    ((row),) = _query(cfg, "SELECT * FROM djmdSongPlaylist WHERE PlaylistID = ? AND "
                      "ContentID = '1'", playlist_id)
    copied = dict(zip(columns, row))
    copied.update(ID="twice-held", TrackNo=3, UUID="twice-held-uuid")
    marks = ", ".join("?" for _ in columns)
    _run(cfg, f"INSERT INTO djmdSongPlaylist ({', '.join(columns)}) VALUES ({marks})",
         *[copied[one] for one in columns])


def test_an_order_file_naming_a_track_the_playlist_holds_twice_refuses(hand, cfg, tmp_path):
    _held_twice(cfg, hand)
    envelope = _refused([*VERB, WARMUP, "4", "--order", _order_file(tmp_path, "4", "1", "2")],
                        playlist_add.INVALID, cfg)
    assert "more than once" in envelope["cause"]["message"]


def test_a_held_row_placed_off_the_plan_is_refused_read_from_sql_before_the_commit(
        hand, cfg, monkeypatch, tmp_path):
    approved = _plan(cfg, ("4",), order=("4", "1", "2"))
    real = playlist_add._place

    def and_one_wrong(db, planned, target):
        real(db, planned, target)
        for song in db.get_playlist_songs(PlaylistID=str(target.ID)):
            if str(song.ContentID) == "2":
                song.TrackNo = 9

    monkeypatch.setattr(playlist_add, "_place", and_one_wrong)
    before = _everything(cfg)
    from cratekit.favorites import spine

    with spine.handle(cfg, write=True) as handle, pytest.raises(Exception) as raised:
        playlist_add.apply(cfg, handle, approved, analysis_roots=[cfg.library.root],
                           playlist=WARMUP)
    assert raised.value.cause.reason == "whitelist-violation"
    assert "not the place" in raised.value.cause.message
    assert _everything(cfg) == before


def test_a_moving_plan_on_a_handle_marked_adds_only_is_refused(hand, cfg):
    approved = _plan(cfg, ("4",), order=("4", "1", "2"))
    before = _everything(cfg)
    from cratekit.favorites import spine

    with spine.handle(cfg, write=True) as handle, rb_writer.adds_only(handle, True), \
            pytest.raises(Exception) as raised:
        playlist_add.apply(cfg, handle, approved, analysis_roots=[cfg.library.root],
                           playlist=WARMUP)
    assert raised.value.cause.reason == "adds-only-violated"
    assert _everything(cfg) == before


def test_a_removed_row_on_the_playlist_is_parked_and_the_live_rows_read_one_to_n(
        hand, cfg, tmp_path):
    """A row marked removed holds no place a live row is given, so Remove from Playlist takes the right one."""
    _run(cfg, "UPDATE djmdSongPlaylist SET rb_local_deleted = 1, TrackNo = 2 WHERE PlaylistID = ? "
         "AND ContentID = '2'", hand)
    _run(cfg, "UPDATE djmdSongPlaylist SET TrackNo = 3 WHERE PlaylistID = ? AND ContentID = '1'",
         hand)
    verb = [*VERB, WARMUP, "--rows", _rows_file(tmp_path, "4", "5"),
            "--order", _order_file(tmp_path, "5", "1", "4")]
    _rehearsed(verb)
    code, acted = _answered(_asked(verb), verb)
    assert code == int(ExitCode.OK), acted
    assert _order(cfg, hand) == ["5", "1", "4"] and _places(cfg, hand) == [1, 2, 3]
    ((parked,),) = _query(cfg, "SELECT TrackNo FROM djmdSongPlaylist WHERE PlaylistID = ? AND "
                          "ContentID = '2'", hand)
    assert int(parked) == 0


def test_a_move_alone_on_a_playlist_with_a_removed_row_parks_it(hand, cfg, tmp_path):
    """No row added, so only the order file's write records the playlist for the closing up."""
    _run(cfg, "UPDATE djmdSongPlaylist SET TrackNo = 3 WHERE PlaylistID = ? AND ContentID = '2'",
         hand)
    _run(cfg, "UPDATE djmdSongPlaylist SET rb_local_deleted = 1, TrackNo = 2 WHERE PlaylistID = ? "
         "AND ContentID = '1'", hand)
    from cratekit.favorites import spine

    with spine.handle(cfg, write=True) as handle:
        handle.add_to_playlist(handle.get_playlist(ID=hand), "4")
        handle.session.commit()
    _run(cfg, "UPDATE djmdSongPlaylist SET TrackNo = 4 WHERE PlaylistID = ? AND ContentID = '4'",
         hand)
    verb = [*VERB, WARMUP, "--rows", _rows_file(tmp_path, "4"),
            "--order", _order_file(tmp_path, "4", "2")]
    _rehearsed(verb)
    code, acted = _answered(_asked(verb), verb)
    assert code == int(ExitCode.OK), acted
    assert _order(cfg, hand) == ["4", "2"] and _places(cfg, hand) == [1, 2]
    ((parked,),) = _query(cfg, "SELECT TrackNo FROM djmdSongPlaylist WHERE PlaylistID = ? AND "
                          "ContentID = '1'", hand)
    assert int(parked) == 0


def _write_with(cfg, monkeypatch, order, change) -> Exception:
    """Apply an ordered plan with ``change`` run after the placing; answer what refused it."""
    approved = _plan(cfg, ("4",), order=order)
    real = playlist_add._place

    def and_then(db, planned, target):
        real(db, planned, target)
        change(db, target)

    monkeypatch.setattr(playlist_add, "_place", and_then)
    from cratekit.favorites import spine

    with spine.handle(cfg, write=True) as handle, pytest.raises(Exception) as raised:
        playlist_add.apply(cfg, handle, approved, analysis_roots=[cfg.library.root],
                           playlist=WARMUP)
    return raised.value


def _song(db, target, content: str):
    return next(one for one in db.get_playlist_songs(PlaylistID=str(target.ID))
                if str(one.ContentID) == content)


def test_a_held_row_moved_to_its_place_with_another_column_changed_is_refused(
        hand, cfg, monkeypatch):
    before = _everything(cfg)

    def and_its_playlist(db, target):
        _song(db, target, "1").PlaylistID = _query(
            cfg, "SELECT ID FROM djmdPlaylist WHERE Name = 'Peak'")[0][0]

    refused = _write_with(cfg, monkeypatch, ("4", "1", "2"), and_its_playlist)
    assert refused.cause.reason == "whitelist-violation"
    assert "held before, changed" in refused.cause.message
    assert _everything(cfg) == before


def test_a_row_added_off_its_planned_place_is_refused_before_the_commit(hand, cfg, monkeypatch):
    before = _everything(cfg)

    def and_the_add_elsewhere(db, target):
        _song(db, target, "4").TrackNo = 7

    refused = _write_with(cfg, monkeypatch, ("4", "1", "2"), and_the_add_elsewhere)
    assert refused.cause.reason == "whitelist-violation"
    assert "row added for '4' is numbered 7" in refused.cause.message
    assert _everything(cfg) == before


def test_two_order_files_with_the_same_add_places_and_other_moves_digest_apart(hand, cfg):
    """Only the moves and the order tell these two apart: the add takes place 3 in both."""
    swapped = _plan(cfg, ("4",), order=("2", "1", "4"))
    kept = _plan(cfg, ("4",), order=("1", "2", "4"))
    assert [one.position for one in swapped.adds] == [3] == [one.position for one in kept.adds]
    assert [one.identity()[1:] for one in swapped.moves] == [("2", 2, 1), ("1", 1, 2)]
    assert kept.moves == () and swapped.digest != kept.digest


def test_nothing_to_write_still_names_an_ignored_order_row(hand, cfg, tmp_path):
    before = _everything(cfg)
    code, envelope = drive([*VERB, WARMUP, "1", "--order", _order_file(tmp_path, "1", "2", "77")])
    assert code == int(ExitCode.OK), envelope
    assert "77" in _said(envelope, playlist_add_cli.NOTHING)
    assert _everything(cfg) == before


def test_a_rehearsal_without_an_order_file_says_what_it_said_before(hand, cfg):
    code, rehearsed = drive([*VERB, WARMUP, "4", "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    said = _said(rehearsed, playlist_add_cli.REHEARSED)
    assert "put on 'Sets / Warmup', read back in order" in said and "moved" not in said


def test_the_engine_refuses_an_order_with_a_new_playlist_on_its_own(hand, cfg):
    """The command line refuses first with the same words, so each layer is driven alone."""
    from cratekit.favorites import spine

    with spine.handle(cfg) as handle, pytest.raises(Exception) as raised:
        playlist_add.plan(cfg, handle, playlist=WARMUP, ids=("4",), new="Fresh", order=("4",))
    assert raised.value.cause.reason == playlist_add.INVALID
    assert "--order is said only when adding to a playlist" in raised.value.cause.message
