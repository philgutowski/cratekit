"""R-2998, R-3008: an INBOX batch that left is neither retired nor called edited on an old list as long as its count.

Through organize's plan, the batch's playlist served by the real adapter over a stand in for
the provider. D1 applies.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from cratekit.core.cause import refuse
from cratekit.modules.outbound import ledger, mirror
from cratekit.organize.steps import NOTHING
from tests.test_organize_edits_before_rotation import A, _account, _mirror_step  # noqa: F401
from tests.test_organize_mirror_edits_u204 import _field_policies as _field_policies  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import _release_process_locks as _release_process_locks
from tests.test_organize_mirror_edits_u204 import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import configured as configured  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import library as library  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import world as world  # noqa: PLC0414
from tests.test_prune_stale_start import Before, _behind

READ = ("playlist_listing", "playlist_tracks", "track_names", "remembers")


@pytest.fixture
def left(world):
    """Batch A holding r1 and r2, agreed, then filed away in rekordbox."""
    world.put_in(A, "r2")
    world.run_all()
    (entry,) = [one for one in ledger.mirror_folders(world.cfg)["INBOX"].playlists.values() if one.name == A]
    assert entry.agreed == {"r1", "r2"}
    world.into_old(world.batch_a)
    return world


def _served(world, monkeypatch, now, old=None) -> Before:
    provider = _behind(world.cfg, monkeypatch, world.account, world.remote(A), list(now), old, READ)
    return provider


def _stays_as_stale(world) -> None:
    area, inbox, step, _shared = _mirror_step(world)
    assert inbox.state == NOTHING and inbox.counts["remove playlist"] == 0 and area.deletes == []
    assert "served stale: it declares 2 track(s) and served 2" in inbox.detail
    assert "then run crate organize again" in inbox.detail
    # NOTHING IS SAID TO BE EDITED, and nobody is told to delete it.
    for said in ("were put in it", "were taken off it", "delete this playlist"):
        assert said not in inbox.detail
    (named,) = step.items
    assert "served stale" in named["why"]


def test_a_batch_with_a_track_swapped_by_hand_is_not_retired_on_the_agreed_list(left, monkeypatch):
    provider = _served(left, monkeypatch, ["r1", "by-hand"], ["r1", "r2"])
    _stays_as_stale(left)
    provider.old = None
    _area, inbox, _step, _shared = _mirror_step(left)
    assert inbox.counts["remove playlist"] == 0
    assert "were put in it" in inbox.detail and "were taken off it" in inbox.detail


def test_a_batch_put_back_as_agreed_is_not_called_edited_on_the_old_list(left, monkeypatch):
    provider = _served(left, monkeypatch, ["r1", "r2"], ["r1", "by-hand"])
    _stays_as_stale(left)
    provider.old = None
    _area, inbox, step, _shared = _mirror_step(left)
    assert inbox.counts["remove playlist"] == 1 and step.items == []


def test_a_right_batch_goes_for_one_more_request(left, monkeypatch):
    provider = _served(left, monkeypatch, ["r1", "r2"])
    _area, inbox, _step, _shared = _mirror_step(left)
    assert inbox.counts["remove playlist"] == 1
    assert (provider.opened, provider.reads) == (1, 2)


def test_a_batch_with_a_track_put_in_stays_and_names_it_for_one_more_request(left, monkeypatch):
    provider = _served(left, monkeypatch, ["r1", "r2", "by-hand"])
    _area, inbox, _step, _shared = _mirror_step(left)
    assert inbox.counts["remove playlist"] == 0 and "were put in it" in inbox.detail
    assert (provider.opened, provider.reads) == (1, 2)


def test_a_track_put_in_and_swapped_since_is_not_named_from_the_old_list(left, monkeypatch):
    """Every agreed track is on the old list, and one more that is no longer there (R-3008)."""
    provider = _served(left, monkeypatch, ["r1", "r2", "put-now"], ["r1", "r2", "put-before"])
    _area, inbox, step, _shared = _mirror_step(left)
    assert inbox.counts["remove playlist"] == 0
    assert "served stale: it declares 3 track(s) and served 3" in inbox.detail
    for said in ("were put in it", "put-before", "delete this playlist"):
        assert said not in inbox.detail and said not in step.items[0]["why"]
    provider.old = None
    _area, inbox, _step, _shared = _mirror_step(left)
    assert "1 track(s) were put in it" in inbox.detail


def test_an_unconfirmed_add_of_the_mirrors_own_retires_nothing_on_an_old_list(world, monkeypatch):
    """It is read as agreed (R-2986), so the batch would be retired on it as on any."""
    ledger.record_mirror_unconfirmed(world.cfg, "INBOX", A, ["r2"])
    world.into_old(world.batch_a)
    provider = _served(world, monkeypatch, ["r1", "by-hand"], ["r1", "r2"])
    _stays_as_stale(world)
    provider.old, provider.members[:] = None, ["r1", "r2"]
    _area, inbox, _step, _shared = _mirror_step(world)
    assert inbox.counts["remove playlist"] == 1


def test_a_batch_no_snapshot_agreed_is_asked_what_it_was_asked(world, monkeypatch):
    world.into_old(world.batch_a)
    real = mirror.departed

    def unagreed(folder, recorded):
        return tuple((name, replace(entry, agreed=None)) for name, entry in real(folder, recorded))

    monkeypatch.setattr(mirror, "departed", unagreed)
    provider = _served(world, monkeypatch, ["r1"])
    _mirror_step(world)
    assert (provider.opened, provider.reads) == (1, 1)


def test_a_batch_read_again_after_a_failed_read_is_asked_too(left, monkeypatch):
    """The first read fails and the second serves the agreed list from before a swap (R-3008)."""
    _served(left, monkeypatch, ["r1", "by-hand"], ["r1", "r2"])
    real, failed = left.account.playlist_listing, []

    def once(one, **asked):
        if one == left.remote(A) and not failed:
            failed.append(one)
            raise refuse("label-playlist-unreadable", "down", origin=("test",))
        return real(one, **asked)

    monkeypatch.setattr(left.account, "playlist_listing", once)
    area, inbox, _step, _shared = _mirror_step(left)
    assert failed and inbox.counts["remove playlist"] == 0 and area.deletes == []
