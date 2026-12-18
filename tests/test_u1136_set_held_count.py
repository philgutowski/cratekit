"""U1136: a set landing's gate counts the rows its INSPIRATION playlist will hold.

Two heard versions resolving to one library row are one membership, so the
gate's ``set tracks`` is the count the write then holds, and a line says how
many were merged. The plan's unit tests build plans by hand; the driven ones
land and backfill on the disposable database, as the U121 suite does.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date

from cratekit.cli.output import digest_of
from cratekit.intake import cli as intake_cli
from cratekit.intake import set_playlist
from cratekit.intake.set_playlist import LANDED, OWNED, Left, Member, SetPlaylistPlan, SetWords
from tests import test_intake_land_account_playlists_native as account_native
from tests import test_intake_land_native as land_native
from tests import test_set_inspiration_playlist as inspiration

# The U121 suite's fixtures and helpers, bound so pytest finds them here.
_platform_seams = land_native._platform_seams
_release_process_locks = land_native._release_process_locks
acknowledged, library = land_native.acknowledged, land_native.library
silence = account_native.silence
native_library, fresh_cache = inspiration.native_library, inspiration.fresh_cache
machine, pinned_day = inspiration.machine, inspiration.pinned_day

MERGED = set_playlist.MERGED


def _plan(*members: Member, left: tuple[Left, ...] = ()) -> SetPlaylistPlan:
    plan = SetPlaylistPlan(
        job_id="job-probe",
        name="1_02_26 Probe DJ Probe Hall jan 26",
        tree_id="inspiration",
        folder_display="INSPIRATION",
        folder_id="folder-1",
        words=SetWords("Probe DJ", "Probe Hall", date(2026, 1, 1)),
        members=members,
        left=left,
        made_on=date(2026, 1, 2),
    )
    return replace(plan, digest=digest_of(set_playlist.identity(plan)))


def _owned(position: int, title: str, row: str) -> Member:
    return Member(position, "Probe", title, OWNED, content_id=row)


def _landed(position: int, title: str, target: str) -> Member:
    return Member(position, "Probe", title, LANDED, target=target)


# The plan


def test_one_owned_row_at_two_positions_is_one_held_row_and_the_screen_says_so():
    plan = _plan(_owned(1, "Echo", "row-1"), _owned(2, "Gamma", "row-2"), _owned(3, "Echo", "row-1"))
    assert [one.position for one in plan.held] == [1, 2], "the first position is kept"
    shown = set_playlist.facts(plan)
    assert shown["set tracks"] == 2
    assert shown[MERGED].startswith("1 heard twice, held once")
    assert shown["set left out"] == 0


def test_a_set_with_no_repeats_shows_no_merge_line():
    plan = _plan(_owned(1, "Echo", "row-1"), _landed(2, "Gamma", "/music/Gamma.flac"))
    shown = set_playlist.facts(plan)
    assert shown["set tracks"] == 2
    assert MERGED not in shown


def test_two_landed_members_on_one_target_are_one_row_and_a_row_and_a_target_are_two():
    """A landing makes one row per target, so two members tied to one staged file are one."""
    plan = _plan(
        _landed(1, "Echo", "/music/Echo.flac"),
        _owned(2, "Gamma", "/music/Echo.flac"),
        _landed(3, "Echo", "/music/Echo.flac"),
        _landed(4, "Delta", "/music/Delta.flac"),
    )
    assert [one.position for one in plan.held] == [1, 2, 4]
    shown = set_playlist.facts(plan)
    assert shown["set tracks"] == 3
    assert shown[MERGED].startswith("1 heard twice, held once")


def test_the_merge_line_counts_every_position_beyond_the_first():
    plan = _plan(*(_owned(n, "Echo", "row-1") for n in range(1, 4)), _owned(4, "Gamma", "row-2"),
                 _owned(5, "Gamma", "row-2"))
    shown = set_playlist.facts(plan)
    assert shown["set tracks"] == 2
    assert shown[MERGED].startswith("3 heard twice, held once")


def test_left_out_is_unchanged_by_a_merge():
    gone = Left(3, "Probe", "Zeta", "missing", set_playlist.NOT_RESOLVED)
    plan = _plan(_owned(1, "Echo", "row-1"), _owned(2, "Echo", "row-1"), left=(gone,))
    shown = set_playlist.facts(plan)
    assert shown["set tracks"] == 1 and shown["set left out"] == 1


# The digest


def test_the_digest_covers_every_member_and_no_derived_count():
    """What is written is a function of the members, so the identity names them, not the count."""
    plan = _plan(_owned(1, "Echo", "row-1"), _owned(2, "Echo", "row-1"))
    assert set(set_playlist.identity(plan)) == {
        "kind", "job", "name", "tree", "folder", "playlist", "folder_display", "words",
        "made_on", "posted_fallback", "members", "left",
    }


def test_plans_whose_distinct_rows_differ_differ_in_digest():
    merged = _plan(_owned(1, "Echo", "row-1"), _owned(2, "Echo", "row-1"))
    apart = _plan(_owned(1, "Echo", "row-1"), _owned(2, "Echo", "row-2"))
    assert len(merged.held) == 1 and len(apart.held) == 2
    assert merged.digest != apart.digest
    one_target = _plan(_landed(1, "Echo", "/music/Echo.flac"), _landed(2, "Echo", "/music/Echo.flac"))
    two_targets = _plan(_landed(1, "Echo", "/music/Echo.flac"), _landed(2, "Echo", "/music/Echo 2.flac"))
    assert one_target.digest != two_targets.digest


def test_the_same_members_give_the_same_digest():
    first = _plan(_owned(1, "Echo", "row-1"), _owned(2, "Echo", "row-1"))
    again = _plan(_owned(1, "Echo", "row-1"), _owned(2, "Echo", "row-1"))
    assert first.digest == again.digest


# The write, driven on the disposable database


def test_a_backfill_naming_one_owned_track_twice_shows_and_writes_one(native_library, silence):
    cfg = inspiration._with_folder(native_library)
    inspiration._owned(cfg, silence, "Three", content_id="held-3")
    inspiration._owned(cfg, silence, "Four", content_id="held-4")
    tracks = {
        "rc_a": inspiration._track("Three"),
        "rc_b": inspiration._track("Four"),
        "rc_c": inspiration._track("Three", isrc="X1"),
    }
    job_id = inspiration._run(inspiration._queued(cfg, tracks, **{
        intake_cli.SOURCE: "x", intake_cli.PAGE: {},
    }))
    acted, shown = inspiration._backfilled(job_id)
    assert shown["set tracks"] == 2
    assert shown[MERGED].startswith("1 heard twice, held once")
    item = inspiration._set_item(acted)
    assert item["count"] == shown["set tracks"] and item["added"] == 2
    assert inspiration._members(cfg, item["id"]) == ["held-3", "held-4"]
    (note,) = inspiration._warned(acted, set_playlist.WRITTEN)
    assert f"holds {shown['set tracks']} track(s)" in note["message"]


def test_a_landing_with_two_heard_versions_of_one_staged_file_counts_one(native_library, silence):
    cfg = inspiration._with_folder(native_library)
    tracks = {
        "rc_a": inspiration._track("One"),
        "rc_b": inspiration._track("Two"),
        "rc_c": inspiration._track("One", isrc="X1"),
    }
    job_id = inspiration._run(inspiration._queued(cfg, tracks, **{
        intake_cli.SOURCE: "x", intake_cli.PAGE: {},
    }))
    inspiration._staged(cfg, silence, "One", "Two")
    acted, shown = inspiration._ok(inspiration._land("--set", job_id, *inspiration.WORDS))
    assert shown["set tracks"] == 2
    assert shown[MERGED].startswith("1 heard twice, held once")
    totals = acted["data"]["totals"]
    assert totals["set playlist tracks"] == shown["set tracks"]
    assert totals["set playlist left out"] == shown["set left out"] == 0
    rows = inspiration._row_ids_by_name(cfg)
    item = inspiration._set_item(acted)
    assert inspiration._members(cfg, item["id"]) == [rows["One"], rows["Two"]]


def test_both_positions_of_a_version_whose_file_did_not_land_are_named_left_out(
    native_library, silence
):
    """One held row at the gate; when its file is refused at the move, each position is named."""
    cfg = inspiration._with_folder(native_library)
    tracks = {"rc_a": inspiration._track("One"), "rc_b": inspiration._track("One", isrc="X1")}
    job_id = inspiration._run(inspiration._queued(cfg, tracks, **{
        intake_cli.SOURCE: "x", intake_cli.PAGE: {},
    }))
    # A batch landed into again by name goes back to its filed folder (U164).
    inspiration._stage(cfg, silence, "Zero")
    inspiration._ok(inspiration._land())
    inspiration._staged(cfg, silence, "One", "Extra")
    (inspiration._music(cfg, inspiration.BATCH) / "One.flac").write_bytes(b"taken")
    acted, shown = inspiration._ok(inspiration._land("--set", job_id, *inspiration.WORDS))
    assert shown["set tracks"] == 1 and shown[MERGED].startswith("1 heard twice, held once")
    totals = acted["data"]["totals"]
    assert totals["set playlist tracks"] == 0 and totals["set playlist left out"] == 2
    (left,) = inspiration._warned(acted, set_playlist.LEFT_OUT)
    assert "1. Probe - One (its file did not land)" in left["message"]
    assert "2. Probe - One (its file did not land)" in left["message"]
