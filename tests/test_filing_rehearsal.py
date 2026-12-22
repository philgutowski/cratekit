"""U1096: the filing after a landing and ``crate adopt apply`` join the rehearsal rule.

On the native suite's disposable database with the routing tree cut over, as
``tests/test_intake_land_filing.py`` files. Nothing here names a real volume,
person or track (D1)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from cratekit.adopt import collection, filing_rule
from cratekit.core import config, rb_writer
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import filing, land_native, native, rehearsal
from tests.cli_drive import drive
from tests.test_cutover_cli import _resume
from tests.test_intake_land_filing import DECLARED, _content_id, _file, _homes
from tests.test_intake_land_filing import _platform_seams as _platform_seams
from tests.test_intake_land_filing import _release_process_locks as _release_process_locks
from tests.test_intake_land_filing import acknowledged as acknowledged
from tests.test_intake_land_filing import cfg as cfg
from tests.test_intake_land_filing import library as library
from tests.test_intake_land_filing import machine as machine
from tests.test_intake_land_filing import native_library as native_library
from tests.test_intake_land_filing import silence as silence
from tests.test_intake_land_native import _answered, _execute, _lands, _query, _shown

REQUIRED = land_native.REHEARSAL_REQUIRED
NEXT = ["intake", "land", "--name", "2026-12-09 next"]
ADOPT = ["adopt", "apply"]
ADOPT_GATE = "adopt.apply.approve"


@pytest.fixture(autouse=True)
def _inbox_order_out_of_scope(monkeypatch):
    """INBOX put newest first is out of this file's scope (U1119): a landing that
    pushes a playlist already there down is a change of its own, which
    ``tests/test_intake_land_inbox_order.py`` reads, so the gaps and filings read
    here are classified alone."""
    from cratekit.intake import native_plan

    monkeypatch.setattr(native, "put_inbox_in_order", lambda *_args: ())
    monkeypatch.setattr(native_plan, "inbox_moves", lambda *_args: ())


def _tree_playlist(cfg: config.Config, content_id: str) -> str:
    """The one playlist under the routing tree holding ``content_id``."""
    rows = _query(
        cfg, "SELECT playlist.ID FROM djmdSongPlaylist member "
        "JOIN djmdPlaylist playlist ON playlist.ID = member.PlaylistID "
        "JOIN djmdPlaylist folder ON folder.ID = playlist.ParentID "
        "JOIN djmdPlaylist tree ON tree.ID = folder.ParentID "
        "WHERE member.ContentID = ? AND tree.Name = ? AND member.rb_local_deleted = 0",
        content_id, DECLARED.tree.display,
    )
    (playlist,), = rows
    return str(playlist)


def _row(cfg: config.Config, name: str) -> str:
    """The one live content row of the file named ``name``, whichever batch it landed in."""
    ((content_id,),) = _query(
        cfg, "SELECT ID FROM djmdContent WHERE FileNameL = ? AND rb_local_deleted = 0", name
    )
    return str(content_id)


def _members(cfg: config.Config, playlist: str) -> list[tuple]:
    """(membership id, content id, TrackNo) of every live row of one playlist, by TrackNo."""
    return _query(
        cfg, "SELECT ID, ContentID, TrackNo FROM djmdSongPlaylist WHERE PlaylistID = ? "
        f"AND {rb_writer.SOFT_DELETE_COLUMN} = 0 ORDER BY TrackNo, ID", playlist,
    )


def _one_filed_then_gapped(
    cfg: config.Config, silence: Path, *, gap: bool = True, rehearse: bool = False
) -> str:
    """One.flac landed and filed, its place made 3 with SQL when ``gap``; answers its tree playlist."""
    _file(cfg, silence, "One.flac", genre="Deep House", energylevel=7)
    acted, _refused = _lands(rehearse=rehearse)
    assert acted["data"]["totals"]["filing"] == filing.FILED
    playlist = _tree_playlist(cfg, _content_id(cfg, "One.flac"))
    if gap:
        _execute(cfg, "UPDATE djmdSongPlaylist SET TrackNo = 3 WHERE PlaylistID = ?", playlist)
    return playlist


def _marks(monkeypatch) -> list[bool]:
    """Every adds only mark a handle takes from here on, in order."""
    seen: list[bool] = []
    real = rb_writer.adds_only

    def spied(db, marked):
        seen.append(bool(marked))
        return real(db, marked)

    monkeypatch.setattr(rb_writer, "adds_only", spied)
    return seen


def _areas(cfg: config.Config) -> list[Path]:
    """Every rehearsal area left on the volume or the machine, its records beside them not counted."""
    roots = (rehearsal.volume_root(cfg), rehearsal.local_root())
    return [one for root in roots if root.is_dir() for one in root.iterdir() if one.is_dir()]


# The landing


def test_a_landing_whose_filing_only_adds_is_skipped_and_files_under_the_mark(
    cfg, silence, monkeypatch
):
    playlist = _one_filed_then_gapped(cfg, silence, gap=False)
    _file(cfg, silence, "Two.flac", genre="Deep House", energylevel=7)
    shown = _shown(NEXT)
    assert shown["plan writes"]["changes"] == 0
    assert shown["rehearsal_verdict"]["verdict"] == "skipped"
    seen = _marks(monkeypatch)
    _refused, run_id = _answered(NEXT)
    code, acted = drive(["--run", run_id, *NEXT])
    assert code == int(ExitCode.OK), acted
    assert acted["data"]["totals"]["filing"] == filing.FILED
    # THE LANDING'S HANDLE AND THE FILING'S MEMBERSHIP HANDLE, each marked.
    assert len(seen) >= 2 and all(seen), seen
    two = _row(cfg, "Two.flac")
    assert [row[1:] for row in _members(cfg, playlist)][-1] == (two, 2)
    assert _areas(cfg) == []


def test_a_filing_into_a_gapped_tree_playlist_is_counted_required_and_rehearsed_on_the_copy(
    cfg, silence
):
    playlist = _one_filed_then_gapped(cfg, silence)
    before = _members(cfg, playlist)
    (held, _one, place), = before
    assert place == 3
    _file(cfg, silence, "Two.flac", genre="Deep House", energylevel=7)
    shown = _shown(NEXT)
    assert shown["plan writes"]["changes"] == 1
    assert shown["rehearsal_verdict"]["verdict"] == "none"
    _refused, run_id = _answered(NEXT)
    code, refused = drive(["--run", run_id, *NEXT])
    assert code == int(ExitCode.REFUSED_BY_POLICY), refused
    assert refused["cause"]["reason"] == REQUIRED
    (changed,) = refused["cause"]["detail"]["rehearsal_requirement"]["changed"]
    assert f"the membership {held} already held in the playlist {playlist}" in changed
    assert _members(cfg, playlist) == before

    code, rehearsed = drive([*NEXT, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    facts = rehearsed["data"]["totals"]["rehearsal"]
    # THE COPY FILED WHAT THE LIVE RUN WILL, and nothing live moved.
    assert facts["filing"] == filing.FILED and facts["filing memberships"] == 1, facts
    assert _members(cfg, playlist) == before
    assert _query(cfg, "SELECT COUNT(*) FROM djmdContent WHERE Title LIKE '%Two%'") == [(0,)]

    code, acted = drive(["--run", run_id, *NEXT])
    assert code == int(ExitCode.OK), acted
    assert acted["data"]["totals"]["filing"] == filing.FILED
    after = _members(cfg, playlist)
    assert [row[2] for row in after] == [1, 2] and after[0][0] == held


def test_a_filing_read_as_adds_only_that_renumbers_a_held_row_is_refused_and_the_landing_stands(
    cfg, silence, monkeypatch
):
    """The backstop: the filing's gaps not read, its commit refused by the mark and rolled back."""
    playlist = _one_filed_then_gapped(cfg, silence)
    before = _members(cfg, playlist)
    _file(cfg, silence, "Two.flac", genre="Deep House", energylevel=7)
    monkeypatch.setattr(
        filing_rule, "read", lambda *_a, pairs, **_k: filing_rule.Reading(adds=sum(map(len, pairs.values())))
    )
    assert _shown(NEXT)["rehearsal_verdict"]["verdict"] == "skipped"
    _refused, run_id = _answered(NEXT)
    code, acted = drive(["--run", run_id, *NEXT])
    assert code == int(ExitCode.OK), acted
    assert acted["data"]["totals"]["filing"] == filing.NOT_FILED
    (warning,) = [one for one in acted["warnings"] if one["code"] == filing.NOT_FILED_WARNING]
    assert "the plan was classified as adds only" in warning["message"]
    assert "which existed before this run, from place 3 to 1" in warning["message"]
    # THE LANDING STANDS, the filing rolled back whole.
    assert _row(cfg, "Two.flac")
    assert _members(cfg, playlist) == before
    assert _homes(cfg, _row(cfg, "Two.flac")) == set()


def test_a_filing_the_hearts_fill_the_source_for_is_read_as_unknown_and_required():
    """A genre half planned before its source holds a track is a change in words."""
    found = land_native.classify(
        SimpleNamespace(rows=(), favorites=None, gaps=(), filing_unread=("the genre Favorites x",))
    )
    assert found.changes == 1 and found.changed == ("the genre Favorites x",)


# crate adopt apply


def _unfiled_two(cfg: config.Config, silence: Path, *, gap: bool, rehearse: bool = False) -> str:
    """One filed (gapped when ``gap``), then Two landed with --land-only; answers One's tree playlist."""
    playlist = _one_filed_then_gapped(cfg, silence, gap=gap, rehearse=rehearse)
    _file(cfg, silence, "Two.flac", genre="Deep House", energylevel=7)
    acted, _refused = _lands(verb=[*NEXT, "--land-only"], rehearse=rehearse)
    assert "filing" not in acted["data"]["totals"]
    # A PROCESS OF ITS OWN READS THE COLLECTION AFRESH, as every real run is.
    collection.reset_cache()
    return playlist


def _adopt_asked() -> tuple[dict, str]:
    """The gate's screen for ``adopt apply`` and an approval recorded on its run."""
    code, refused = drive(ADOPT)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    run_id = refused["run_id"]
    decided, envelope = drive(["run", "decide", run_id, ADOPT_GATE, "approve", "--actor", "a-person"])
    assert decided == int(ExitCode.OK), envelope
    return refused["cause"]["detail"]["shown"], run_id


def _queued_and_run(run_id: str) -> dict:
    code, queued = drive(["--run", run_id, *ADOPT])
    assert code == int(ExitCode.OK), queued
    code, resumed = drive(_resume(queued["data"]["job_id"]))
    assert code == int(ExitCode.OK), resumed
    return resumed


def test_adopt_apply_of_an_adds_only_plan_is_skipped_and_files_under_the_mark(
    cfg, silence, monkeypatch
):
    playlist = _unfiled_two(cfg, silence, gap=False)
    shown, run_id = _adopt_asked()
    # ONE'S MEMBERSHIP, ALREADY HELD, IS NO ADD: only Two's is inserted.
    assert shown["plan writes"] == {"adds": 1, "changes": 0}
    assert shown["rehearsal_verdict"]["verdict"] == "skipped"
    code, skipped = drive([*ADOPT, "--if-required"])
    assert code == int(ExitCode.OK), skipped
    assert skipped["data"]["progress"]["rehearsal"]["verdict"] == "skipped"
    assert _areas(cfg) == []
    seen = _marks(monkeypatch)
    _queued_and_run(run_id)
    assert seen and all(seen), seen
    assert [row[1:] for row in _members(cfg, playlist)][-1] == (_row(cfg, "Two.flac"), 2)


def test_adopt_apply_into_a_gapped_playlist_is_refused_unrehearsed_then_rehearsed_and_applied(
    cfg, silence
):
    playlist = _unfiled_two(cfg, silence, gap=True)
    before = _members(cfg, playlist)
    (held, _one, _place), = before
    shown, run_id = _adopt_asked()
    assert shown["plan writes"] == {"adds": 1, "changes": 1}
    assert shown["rehearsal_verdict"]["verdict"] == "none"
    code, refused = drive(["--run", run_id, *ADOPT])
    assert code == int(ExitCode.REFUSED_BY_POLICY), refused
    assert refused["cause"]["reason"] == REQUIRED
    assert "crate adopt apply --rehearse" in refused["cause"]["message"]
    assert _members(cfg, playlist) == before

    code, rehearsed = drive([*ADOPT, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    facts = rehearsed["data"]["progress"]["rehearsal"]
    assert facts["memberships"] == 1 and facts["integrity"] == "ok", facts
    # NOTHING LIVE MOVED, and the area is gone.
    assert _members(cfg, playlist) == before
    assert _homes(cfg, _row(cfg, "Two.flac")) == set()
    assert _areas(cfg) == []

    _queued_and_run(run_id)
    after = _members(cfg, playlist)
    assert [row[2] for row in after] == [1, 2] and after[0][0] == held


def test_a_gap_in_a_playlist_adopt_apply_inserts_nothing_into_is_no_change(cfg, silence):
    """The review's drive: One filed and gapped, Two filed elsewhere; One's playlist is never closed up."""
    playlist = _one_filed_then_gapped(cfg, silence)
    before = _members(cfg, playlist)
    _file(cfg, silence, "Two.flac", genre="Techno", energylevel=8)
    _lands(verb=[*NEXT, "--land-only"])
    collection.reset_cache()
    shown, run_id = _adopt_asked()
    assert shown["plan writes"] == {"adds": 1, "changes": 0}
    assert shown["rehearsal_verdict"]["verdict"] == "skipped"
    _queued_and_run(run_id)
    assert _members(cfg, playlist) == before
    assert _homes(cfg, _row(cfg, "Two.flac")) != set()


def test_a_gap_made_after_the_rehearsal_makes_it_no_rehearsal_of_this_plan(cfg, silence):
    playlist = _unfiled_two(cfg, silence, gap=True)
    _shown_first, run_id = _adopt_asked()
    code, rehearsed = drive([*ADOPT, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    _execute(cfg, "UPDATE djmdSongPlaylist SET TrackNo = 5 WHERE PlaylistID = ?", playlist)
    code, refused = drive(["--run", run_id, *ADOPT])
    assert code == int(ExitCode.REFUSED_BY_POLICY), refused
    assert refused["cause"]["reason"] == REQUIRED


def test_the_worker_holds_the_rule_on_a_job_this_verb_queued(cfg, silence, monkeypatch):
    """A gap made after the job was queued is refused by the worker, before anything is written."""
    playlist = _unfiled_two(cfg, silence, gap=False)
    _shown_first, run_id = _adopt_asked()
    code, queued = drive(["--run", run_id, *ADOPT])
    assert code == int(ExitCode.OK), queued
    _execute(cfg, "UPDATE djmdSongPlaylist SET TrackNo = 3 WHERE PlaylistID = ?", playlist)
    before = _members(cfg, playlist)
    code, resumed = drive(_resume(queued["data"]["job_id"]))
    assert code != int(ExitCode.OK), resumed
    assert REQUIRED in json.dumps(resumed["cause"])
    assert _members(cfg, playlist) == before


# The genre half's reading, and a genre half the mark refuses


def _folder(bucket: str, playlist_id: str, *, members=(), present=(), wanted=()):
    return SimpleNamespace(
        bucket=bucket, playlist_id=playlist_id, members=tuple(members), present=tuple(present),
        adds=tuple(one for one in wanted if one not in present),
    )


def _genre(monkeypatch, folders=(), refused: str | None = None, favourites=()) -> None:
    """The additive half planned as ``folders`` over a source of ``favourites``, or refused."""
    from cratekit.core.cause import refuse
    from cratekit.write import genre_favorites

    monkeypatch.setattr(genre_favorites, "favorites_class", lambda _declared: object())

    def planned(*_args):
        if refused is not None:
            raise refuse(refused, "the source holds no live track", origin=("tests",))
        return SimpleNamespace(folders=tuple(folders), source_id="source")

    monkeypatch.setattr(genre_favorites, "plan_refresh", planned)
    monkeypatch.setattr(genre_favorites, "live_members", lambda _db, _id: frozenset(favourites))


def _genre_reading(**how):
    return filing_rule._genre_into(
        None, None, DECLARED, None, how.pop("filed", {}),
        how.pop("hearted", frozenset()), source_fills=how.pop("source_fills", False),
    )


def test_the_genre_favorites_the_additive_half_adds_to_are_read(monkeypatch):
    _genre(monkeypatch, [
        _folder("techno", "p-favourite-filed"),
        _folder("trance", "p-plain-filed"),
        _folder("house", "p-lacking", members=("a",), wanted=("a",)),
        _folder("disco", "p-hearted", members=("owned",)),
        _folder("jazz", "p-held", members=("b",), present=("b",), wanted=("b",)),
        _folder("soul", "p-new-heart"),
        _folder("afro", ""),
    ], favourites=("fav", "b"))
    into, made, adds, unread = _genre_reading(
        filed={
            "techno": ["fav"], "trance": ["plain"], "jazz": ["b"], "soul": [None],
            "afro": [None],
        },
        hearted=frozenset({"owned"}),
    )
    # A favourite filed, one missing now, an owned heart beside, a new row hearted: never a
    # row that is no favourite, nor one its Favorites already holds (round two's finding).
    assert into == ("p-favourite-filed", "p-lacking", "p-hearted", "p-new-heart")
    assert (made, adds, unread) == (1, 5, ())


def test_an_empty_source_skips_unless_the_landing_fills_it(monkeypatch):
    from cratekit.write import genre_favorites

    _genre(monkeypatch, refused=genre_favorites.SOURCE_MISSING)
    assert _genre_reading() == ((), 0, 0, ())
    into, _made, _adds, unread = _genre_reading(source_fills=True)
    assert into == () and len(unread) == 1
    assert "could not be planned before it runs" in unread[0]


def test_a_genre_half_refused_otherwise_is_unknown_whatever_fills_it(monkeypatch):
    _genre(monkeypatch, refused="tree-unconverged")
    assert len(_genre_reading()[3]) == 1


def test_the_rows_already_held_that_the_hearts_make_favourites_are_named():
    held, new = Path("/l/held.flac"), Path("/l/new.flac")
    rows = SimpleNamespace(
        rows=(
            SimpleNamespace(target=held, action="present", content_id="r-held"),
            SimpleNamespace(target=new, action="add", content_id=None),
        ),
        favorites=SimpleNamespace(
            items=(SimpleNamespace(target=held), SimpleNamespace(target=new)),
            owned=(SimpleNamespace(content_id="r-owned"),),
        ),
    )
    from cratekit.intake import native

    rows.rows[0].action = native.PRESENT
    rows.rows[1].action = native.ADD
    assert land_native._hearted(rows) == frozenset({"r-held", "r-owned"})
    assert land_native._hearted(SimpleNamespace(rows=(), favorites=None)) == frozenset()


def test_a_genre_half_the_mark_refuses_is_said_and_the_rows_stay_filed(cfg, silence, monkeypatch):
    """The review's finding one, at its seam: a refused genre half never reads as a clean filing."""
    from cratekit.write import genre_favorites

    refused = genre_favorites.AdditiveOutcome(
        skipped="this commit would change what the library already held",
        cause=rb_writer.ADDS_ONLY_VIOLATED,
    )
    monkeypatch.setattr(genre_favorites, "refresh_additive", lambda *_a, **_k: refused)
    _file(cfg, silence, "One.flac", genre="Deep House", energylevel=7)
    acted, _refused = _lands()
    assert acted["data"]["totals"]["filing"] == filing.FILED
    (warning,) = [
        one for one in acted["warnings"] if one["code"] == filing.FAVORITES_NOT_FILED_WARNING
    ]
    assert rb_writer.ADDS_ONLY_VIOLATED in warning["message"]
    assert _homes(cfg, _content_id(cfg, "One.flac")) != set()


def test_a_genre_half_that_skips_as_live_would_says_nothing(cfg, silence):
    """The fixture's source is empty, so the half skips on every run alike, and no note is owed."""
    _file(cfg, silence, "One.flac", genre="Deep House", energylevel=7)
    acted, _refused = _lands()
    codes = [one["code"] for one in acted.get("warnings", [])]
    assert filing.FAVORITES_NOT_FILED_WARNING not in codes


# The proof, and the worker's rule for this verb's jobs alone


@pytest.mark.rehearsal_unproven
def test_an_unproven_adopt_apply_is_required_then_proven_by_its_rehearsed_apply(cfg, silence):
    from cratekit.intake import rehearsal_rule

    # EVERY VERB UNPROVEN HERE, so each landing is rehearsed first.
    _unfiled_two(cfg, silence, gap=False, rehearse=True)
    assert rehearsal_rule.last_proven("adopt apply") is None
    shown, run_id = _adopt_asked()
    assert shown["plan writes"]["changes"] == 0
    assert "no recorded live apply" in shown["rehearsal requirement"]
    code, refused = drive(["--run", run_id, *ADOPT])
    assert refused["cause"]["reason"] == REQUIRED, refused
    code, rehearsed = drive([*ADOPT, "--rehearse", "--if-required"])
    assert code == int(ExitCode.OK), rehearsed
    kept = rehearsed["data"]["progress"]["rehearsal"]["run"]
    _queued_and_run(run_id)
    proven = rehearsal_rule.last_proven("adopt apply")
    assert proven is not None and proven["rehearsal_run"] == kept, proven


def test_a_job_another_verb_queued_is_not_held_to_this_verb_s_rule(cfg, silence, monkeypatch):
    """``crate organize`` queues the same worker without the key: no judgment, no mark."""
    from dataclasses import replace

    from cratekit.adopt import apply_cli
    from cratekit.core import jobs

    _unfiled_two(cfg, silence, gap=False)
    _shown_first, run_id = _adopt_asked()
    code, queued = drive(["--run", run_id, *ADOPT])
    assert code == int(ExitCode.OK), queued
    with jobs.open_store() as store:
        job = jobs.get(store, queued["data"]["job_id"])
    assert job.payload[apply_cli.RULE_KEY] is True
    unruled = replace(
        job, payload={key: value for key, value in job.payload.items() if key != apply_cli.RULE_KEY}
    )

    def never(*_args):
        raise AssertionError("judged a job this verb did not queue")

    monkeypatch.setattr(apply_cli, "judged", never)
    seen = _marks(monkeypatch)
    apply_cli.handle(unruled, None, cfg)
    assert not any(seen), seen
    assert _homes(cfg, _row(cfg, "Two.flac")) != set()


# A gapped genre Favorites, driven through both verbs (round two's finding)


def _genre_favorites_gapped(cfg: config.Config, silence: Path) -> tuple[str, str]:
    """One filed into Deep House; All Favorites holds One; Deep House's Favorites holds One at 3.

    Answers (Favorites playlist, All Favorites playlist).
    """
    from tests.test_intake_land_account_playlists_native import _opened

    playlist = _one_filed_then_gapped(cfg, silence, gap=False)
    one = _row(cfg, "One.flac")
    ((folder,),) = _query(cfg, "SELECT ParentID FROM djmdPlaylist WHERE ID = ?", playlist)
    with _opened(cfg) as handle:
        source = handle.create_playlist("All Favorites")
        handle.add_to_playlist(source, one)
        favorites = handle.create_playlist("Favorites", parent=handle.get_playlist(ID=str(folder)))
        handle.add_to_playlist(favorites, one)
        handle.session.commit()
        ids = str(favorites.ID), str(source.ID)
    _execute(cfg, "UPDATE djmdSongPlaylist SET TrackNo = 3 WHERE PlaylistID = ?", ids[0])
    collection.reset_cache()
    return ids


def test_a_landing_whose_new_row_is_no_favourite_closes_no_genre_favorites(cfg, silence):
    favorites, _source = _genre_favorites_gapped(cfg, silence)
    before = _members(cfg, favorites)
    _file(cfg, silence, "Two.flac", genre="Deep House", energylevel=7)
    shown = _shown(NEXT)
    assert shown["plan writes"]["changes"] == 0, shown["plan writes"]
    _refused, run_id = _answered(NEXT)
    code, acted = drive(["--run", run_id, *NEXT])
    assert code == int(ExitCode.OK), acted
    assert _members(cfg, favorites) == before


def test_adopt_apply_counts_a_genre_favorites_only_a_favourite_joins(cfg, silence):
    favorites, source = _genre_favorites_gapped(cfg, silence)
    _file(cfg, silence, "Two.flac", genre="Deep House", energylevel=7)
    _lands(verb=[*NEXT, "--land-only"])
    collection.reset_cache()
    shown, _run = _adopt_asked()
    assert shown["plan writes"]["changes"] == 0, shown["plan writes"]
    # Two made a favourite: Deep House's Favorites now gains it, and its gap closes.
    _execute(
        cfg, "INSERT INTO djmdSongPlaylist (ID, PlaylistID, ContentID, TrackNo, UUID, "
        "rb_local_deleted) SELECT 'm-two', ?, ?, 2, 'u-two', 0", source, _row(cfg, "Two.flac"),
    )
    collection.reset_cache()
    shown, run_id = _adopt_asked()
    assert shown["plan writes"]["changes"] == 1, shown["plan writes"]
    code, refused = drive(["--run", run_id, *ADOPT])
    assert refused["cause"]["reason"] == REQUIRED, refused
    (changed,) = refused["cause"]["detail"]["rehearsal_requirement"]["changed"]
    assert f"already held in the playlist {favorites} moves from place 3 to 1" in changed


def test_a_reading_s_unread_parts_are_changes_beside_its_gaps():
    """What adopt apply reads of a genre half it cannot plan is a change, as the landing's is."""
    read = filing_rule.Reading(adds=2, gaps=(("p1", "m1", 3, 1),), unread=("the genre half x",))
    found = read.classified()
    assert (found.adds, found.changes) == (2, 2)
    assert found.changed[-1] == "the genre half x"
    assert not found.adds_only


# Each rehearsal guard alone (U1189, R-2594): the copy's own refusals and warnings


def _genre_half_refused(monkeypatch) -> None:
    """The additive half refused by the mark wherever it runs from here on."""
    from cratekit.write import genre_favorites

    refused = genre_favorites.AdditiveOutcome(
        skipped="this commit would change what the library already held",
        cause=rb_writer.ADDS_ONLY_VIOLATED,
    )
    monkeypatch.setattr(genre_favorites, "refresh_additive", lambda *_a, **_k: refused)


def test_adopt_apply_s_rehearsal_refuses_a_genre_half_the_copy_did_not_write_whole(
    cfg, silence, monkeypatch
):
    """``_rehearsed_write``: a genre half that reads back otherwise is no rehearsal of it."""
    playlist = _unfiled_two(cfg, silence, gap=True)
    before = _members(cfg, playlist)
    _adopt_asked()
    _genre_half_refused(monkeypatch)
    code, refused = drive([*ADOPT, "--rehearse"])
    assert code != int(ExitCode.OK), refused
    assert "the genre Favorites were not written whole on the copy" in json.dumps(refused["cause"])
    assert _members(cfg, playlist) == before


def test_adopt_apply_s_rehearsal_refuses_a_row_the_copy_s_tree_cannot_place(
    cfg, silence, monkeypatch
):
    """``_refuse_unplaced_rehearsed``: the copy's membership write skipping a row stops it."""
    from dataclasses import replace

    from cratekit.adopt import apply_cli

    playlist = _unfiled_two(cfg, silence, gap=True)
    before = _members(cfg, playlist)
    _adopt_asked()
    real = apply_cli._write_memberships

    def unplaced(*args, **kwargs):
        report = real(*args, **kwargs)
        return replace(report, skipped=(SimpleNamespace(requested=Path("/probe/Two.flac")),))

    monkeypatch.setattr(apply_cli, "_write_memberships", unplaced)
    code, refused = drive([*ADOPT, "--rehearse"])
    assert code != int(ExitCode.OK), refused
    said = json.dumps(refused["cause"])
    assert "could not be placed in the copy's library tree: /probe/Two.flac" in said, said
    assert _members(cfg, playlist) == before


def test_a_landing_s_rehearsal_whose_copy_refuses_its_filing_says_so(cfg, silence, monkeypatch):
    """The copy's filing marked as the live one will be, and its refusal warned.

    The filing's gap left unread, so the plan reads adds only and both handles
    are marked: the copy's filing renumbers a held row, the mark refuses it,
    and the rehearsal says ``intake-rehearsal-not-filed``. Unmarked, the copy
    would file it whole and read cleaner than the live run will.
    """
    playlist = _one_filed_then_gapped(cfg, silence)
    before = _members(cfg, playlist)
    _file(cfg, silence, "Two.flac", genre="Deep House", energylevel=7)
    monkeypatch.setattr(
        filing_rule, "read", lambda *_a, pairs, **_k: filing_rule.Reading(adds=sum(map(len, pairs.values())))
    )
    code, rehearsed = drive([*NEXT, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    facts = rehearsed["data"]["totals"]["rehearsal"]
    assert facts["filing"] == filing.NOT_FILED, facts
    (warning,) = [
        one for one in rehearsed["warnings"] if one["code"] == filing.REHEARSAL_NOT_FILED_WARNING
    ]
    assert f"were not filed there ({filing.NOT_FILED})" in warning["message"], warning
    assert "the plan was classified as adds only" in warning["message"]
    assert _members(cfg, playlist) == before


def test_a_landing_s_rehearsal_whose_copy_adds_no_genre_favorites_says_so(
    cfg, silence, monkeypatch
):
    """A filing the copy filed whole with its genre half refused is warned, not read as clean."""
    _genre_half_refused(monkeypatch)
    _file(cfg, silence, "One.flac", genre="Deep House", energylevel=7)
    code, rehearsed = drive([*NEXT, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    facts = rehearsed["data"]["totals"]["rehearsal"]
    assert facts["filing"] == filing.FILED and facts["filing favorites skipped"], facts
    (warning,) = [
        one for one in rehearsed["warnings"] if one["code"] == filing.REHEARSAL_NOT_FILED_WARNING
    ]
    assert "their genre Favorites were not added there" in warning["message"], warning
    assert rb_writer.ADDS_ONLY_VIOLATED in warning["message"]


def test_a_landing_s_rehearsal_leaves_no_collection_of_its_copy_cached(cfg, silence):
    """``file_rehearsed`` forgets the collection it read off the copy, so no later read meets it."""
    _file(cfg, silence, "One.flac", genre="Deep House", energylevel=7)
    collection.reset_cache()
    code, rehearsed = drive([*NEXT, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    assert rehearsed["data"]["totals"]["rehearsal"]["filing"] == filing.FILED
    assert collection._CACHE == {} and collection._INDEX == {}
