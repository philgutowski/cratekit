"""U1238: a twin renamed beside a playlist the same sync makes in rekordbox (U202)."""

from __future__ import annotations

import pytest

from cratekit.modules.outbound import pairs
from cratekit.sync import pair_rename
from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_back import LONG_AGO, in_rekordbox, on_account
from tests.test_sync_pair_discover import _codes, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414


@pytest.mark.parametrize("top", [False, True])
def test_a_name_a_playlist_made_by_the_same_sync_takes_is_refused_and_the_rest_syncs(world, cfg, top):
    folder = None if top else world.folder("GIG READY")
    shelf = "Playlists" if top else "GIG READY"
    world.playlist("Opener", "1", under=folder)
    twin = world.playlist("Old", "2", under=folder)
    for track in ("t1", "t2", "t4", "t5"):
        world.dates[track] = LONG_AGO
    exited(sync())
    store = pairs.PairStore(cfg)
    account = next(one.account_id for one in store.all().values() if one.rekordbox_id == str(twin))
    # As ``sync twins`` leaves one: named as on the account, wherever a person then filed it.
    store._replace(account, twin=True, name="Old")
    world.account.titles[account] = "Closer"
    on_account(world, f"{shelf} Closer", shelf, "t4")
    world.account.playlists[world.titled(f"{shelf} Opener")].append("t5")
    envelope = exited(sync())
    assert pair_rename.REFUSED in _codes(envelope)
    inside = in_rekordbox(world, folder)
    assert inside["Old"] == str(twin)
    assert world.held(inside["Closer"]) == ["4"] and world.held(inside["Opener"]) == ["1", "5"]
