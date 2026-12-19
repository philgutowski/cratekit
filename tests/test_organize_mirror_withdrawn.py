"""U1161: a row linked to a provider track since withdrawn is matched again, not refused for good.

The recording fake account stands in for the provider: ``unaddable`` is a
track an add refuses, ``withdrawn`` one ``track_offered`` answers False, and
a row's current release is whatever its catalogue names now. D1 applies.
"""

from __future__ import annotations

from cratekit.modules.outbound import ledger, mirror
from cratekit.organize import account_mirror
from cratekit.organize.steps import NOTHING, PLANNED, Area
from tests.test_label_workers import installed as installed  # noqa: PLC0414 - fixture
from tests.test_organize_mirror import World, folder, row, single
from tests.test_organize_mirror import world as world  # noqa: PLC0414 - fixture

RUN = "2026-12-19T10:00:00Z-u1161"


def _plan(world: World, run: account_mirror.Run | None = None) -> Area:
    area = Area(name="account")
    account_mirror.add_steps(world.cfg, area, lambda: world.account, run)
    return area


def _shown(run: str = RUN) -> account_mirror.Run:
    return account_mirror.Run(run_id=run, record=True)


def _decided(run: str = RUN) -> account_mirror.Run:
    return account_mirror.Run(run_id=run, record=True, decided=True)


def _refused_once(world: World, *withdrawn: int, low=(1, 2)) -> None:
    """Techno Low mirrored once, the provider refusing ``r<n>`` for each of ``withdrawn``."""
    world.account.unaddable.update(f"r{n}" for n in withdrawn)
    world.mirror(folder("Techno", Low=low))
    world.run()
    for n in withdrawn:
        assert f"r{n}" in _refused(world, "Techno", "Techno Low")


def _refused(world: World, name: str, title: str) -> frozenset[str]:
    return ledger.mirror_folders(world.cfg)[name].playlists[title].refused


def _withdraw(world: World, n: int, *, now: str | None) -> None:
    """The provider withdraws ``r<n>``; its row's current release is ``now``, or none."""
    world.account.withdrawn.add(f"r{n}")
    if now is None:
        world.account.catalog.pop(f"c{n}", None)
    else:
        world.account.catalog[f"c{n}"] = now


def _low(area: Area) -> dict:
    (step,) = area.steps
    return step.items[1]


def test_a_withdrawn_track_with_a_current_release_is_matched_again_and_added(world):
    _refused_once(world, 2)
    _withdraw(world, 2, now="r902")
    area = _plan(world, _shown())
    item = _low(area)
    assert item["withdrawn, matched again"] == 1 and item["add"] == 1
    assert "refused before" not in item and "unmatched" not in item
    assert area.steps[0].state == PLANNED
    world.apply(area)
    assert world.held("Techno Low") == ["r1", "r902"]
    assert ledger.mirror_links(world.cfg)["c2"] == ("r902", "ISRC00002")
    assert "r2" not in _refused(world, "Techno", "Techno Low")
    asked = len(world.account.offers_asked)
    # THE NEXT RUN ASKS NOTHING: the row is linked to its current release.
    again = _plan(world, _shown("2026-12-20T10:00:00Z-u1161"))
    assert again.steps[0].state == NOTHING
    assert len(world.account.offers_asked) == asked


def test_a_withdrawn_track_with_no_current_release_is_named_unmatched_and_not_asked_again(world):
    _refused_once(world, 2)
    _withdraw(world, 2, now=None)
    area = _plan(world, _shown())
    item = _low(area)
    assert item["withdrawn, unmatched"] == 1 and "refused before" not in item
    (named,) = item["unmatched"]
    assert named.startswith("Artist 2 - Title 2: ") and mirror.WITHDRAWN in named
    assert "c2" not in ledger.mirror_links(world.cfg)
    assert mirror.WITHDRAWN in ledger.mirror_misses(world.cfg)["c2"][0]
    assert "r2" not in _refused(world, "Techno", "Techno Low")
    asked, matched = len(world.account.offers_asked), len(world.account.matches)
    later = _low(_plan(world, _shown("2026-12-20T10:00:00Z-u1161")))
    # REMEMBERED: named again with its reason, and the provider asked nothing.
    assert later["withdrawn, unmatched"] == 1 and later["unmatched"] == [named]
    assert len(world.account.offers_asked) == asked and len(world.account.matches) == matched


def test_a_refused_track_the_provider_still_serves_stays_refused_before(world):
    _refused_once(world, 2)
    item = _low(_plan(world, _shown()))
    assert item["refused before"] == 1 and item["add"] == 0
    assert "withdrawn, matched again" not in item and "withdrawn, unmatched" not in item
    assert world.account.offers_asked == ["r2"]
    assert ledger.mirror_links(world.cfg)["c2"][0] == "r2"
    assert "r2" in _refused(world, "Techno", "Techno Low")


def test_a_check_that_says_nothing_keeps_the_track_refused_before(world):
    _refused_once(world, 2)
    world.account.offer_unknown.add("r2")
    world.account.catalog["c2"] = "r902"
    item = _low(_plan(world, _shown()))
    assert item["refused before"] == 1 and item["add"] == 0
    assert ledger.mirror_links(world.cfg)["c2"][0] == "r2"


def test_a_check_that_fails_keeps_today_and_asks_nothing_more(world, monkeypatch):
    from cratekit.core.cause import refuse

    _refused_once(world, 2, 3, low=(1, 2, 3))
    asked = []

    def failing(remote_id):
        asked.append(remote_id)
        raise refuse("unavailable-transient", "the provider did not answer", origin=("test",))

    monkeypatch.setattr(world.account, "track_offered", failing)
    area = _plan(world, _shown())
    item = _low(area)
    assert item["refused before"] == 2 and len(asked) == 1
    assert "not checked" in area.facts[account_mirror.PLAN_FACT]


def test_one_read_per_withdrawn_id_however_many_playlists_refused_it(world):
    world.account.unaddable.add("r2")
    world.mirror(folder("Techno", Low=(1, 2), Med=(2, 3)), folder("House", Low=(2,)))
    world.run()
    _withdraw(world, 2, now="r902")
    # ONE READ OF THE WITHDRAWN TRACK AND ONE OF ITS CURRENT RELEASE, for three rows.
    area = _plan(world, _shown())
    assert world.account.offers_asked == ["r2", "r902"]
    # Techno's two playlists and House's one each take the current release.
    assert [sum(item.get("withdrawn, matched again", 0) for item in one.items[1:]) for one in area.steps] == [2, 1]
    assert "2 of them withdrawal check(s)" in area.facts[account_mirror.PLAN_FACT]


def test_an_apply_stopped_part_way_keeps_the_relink(world):
    _refused_once(world, 2)
    _withdraw(world, 2, now="r902")
    area = _plan(world, _shown())
    world.account.fail_on = frozenset({"r902"})
    try:
        world.apply(_plan(world, _decided()))
    except Exception:  # noqa: BLE001 - the stop is the scenario
        pass
    assert ledger.mirror_links(world.cfg)["c2"] == ("r902", "ISRC00002")
    assert "r2" not in _refused(world, "Techno", "Techno Low")
    world.account.fail_on = frozenset()
    asked = len(world.account.offers_asked)
    world.apply(_plan(world, _shown("2026-12-20T10:00:00Z-u1161")))
    assert world.held("Techno Low") == ["r1", "r902"]
    assert len(world.account.offers_asked) == asked
    assert area.steps[0].state == PLANNED


def test_the_gates_rebuild_shows_the_same_counts_and_digest(world):
    _refused_once(world, 2, 3, low=(1, 2, 3))
    _withdraw(world, 2, now="r902")
    _withdraw(world, 3, now=None)
    shown = _plan(world, _shown())
    asked = len(world.account.offers_asked)
    decided = _plan(world, _decided())
    assert decided.steps[0].digest == shown.steps[0].digest
    assert decided.steps[0].items == shown.steps[0].items
    assert len(world.account.offers_asked) == asked
    world.apply(decided)
    assert world.held("Techno Low") == ["r1", "r902"]


def test_a_landed_row_whose_own_track_was_withdrawn_is_not_offered_it_again(world, monkeypatch):
    monkeypatch.setattr(account_mirror, "landed_tracks", lambda _cfg: {"c2": "r2"})
    _refused_once(world, 2)
    _withdraw(world, 2, now=None)
    _plan(world, _shown())
    item = _low(_plan(world, _shown("2026-12-20T10:00:00Z-u1161")))
    assert item["withdrawn, unmatched"] == 1 and item["add"] == 0


def test_the_body_stars_shape_three_rows_with_no_release_and_two_with_new_ids(world):
    """The 2026-12-19 case, made up names: five remix rows refused, all withdrawn."""
    gone = (2, 3, 4, 5, 6)
    _refused_once(world, *gone, low=(1, *gone))
    for n in (2, 3, 4):
        _withdraw(world, n, now=None)
    _withdraw(world, 5, now="r905")
    _withdraw(world, 6, now="r906")
    area = _plan(world, _shown())
    item = _low(area)
    assert item["withdrawn, matched again"] == 2 and item["withdrawn, unmatched"] == 3
    assert item["add"] == 2 and "refused before" not in item
    assert sorted(line.split(":")[0] for line in item["unmatched"]) == [
        f"Artist {n} - Title {n}" for n in (2, 3, 4)
    ]
    world.apply(_plan(world, _decided()))
    assert world.held("Techno Low") == ["r1", "r905", "r906"]
    assert _refused(world, "Techno", "Techno Low") == frozenset()


def test_a_rematch_whose_candidates_could_not_be_read_leaves_the_row_as_it_was(world):
    _refused_once(world, 2)
    _withdraw(world, 2, now=None)
    world.account.reasons["c2"] = f"one release: {mirror.UNREAD}"
    item = _low(_plan(world, _shown()))
    assert item["refused before"] == 1 and "withdrawn, unmatched" not in item
    assert ledger.mirror_links(world.cfg)["c2"][0] == "r2"
    assert "c2" not in ledger.mirror_misses(world.cfg)
    assert "r2" in _refused(world, "Techno", "Techno Low")


def test_a_rematch_that_names_the_withdrawn_track_again_is_no_current_release(world):
    _refused_once(world, 2)
    world.account.withdrawn.add("r2")
    item = _low(_plan(world, _shown()))
    assert item["withdrawn, unmatched"] == 1 and item["add"] == 0
    assert "c2" not in ledger.mirror_links(world.cfg)


def test_a_withdrawal_leaves_a_link_recorded_since_to_another_track(installed):
    ledger.record_mirror_links(installed, {"c2": ("r902", "ISRC00002"), "c3": ("r3", "ISRC00003")})
    ledger.record_mirror_withdrawn(installed, {"c2": "r2", "c3": "r3"})
    assert ledger.mirror_links(installed) == {"c2": ("r902", "ISRC00002")}


def test_a_landed_row_answered_by_its_own_track_is_checked_too(world, monkeypatch):
    monkeypatch.setattr(account_mirror, "landed_tracks", lambda _cfg: {"c2": "r2"})
    _refused_once(world, 2)
    _withdraw(world, 2, now="r902")
    # RETAGGED, so its link is not read and the landing answers it.
    world.mirror(single("Techno", "Techno Low", row(1), row(2, isrc="ISRC09902")))
    world.account.catalog["c2"] = "r902"
    item = _low(_plan(world, _shown()))
    assert item["withdrawn, matched again"] == 1 and item["add"] == 1
    assert world.account.offers_asked == ["r2", "r902"]


def test_the_folders_own_apply_drops_the_withdrawn_link_before_it_links_again(world):
    _refused_once(world, 2)
    _withdraw(world, 2, now="r902")
    cfg = world.cfg
    recorded = ledger.mirror_folders(cfg)
    matcher = mirror.Matcher(
        world.account, ledger.mirror_links(cfg), lambda one: mirror.Identity(isrc=one.isrc),
        refused=recorded["Techno"].playlists["Techno Low"].refused,
    )
    planned = mirror.plan(
        folder("Techno", Low=(1, 2)), world.account, recorded=recorded["Techno"],
        root=world.account.folders(), matcher=matcher,
    )
    assert planned.withdrawn == {"c2": "r2"}
    mirror.apply(cfg, world.account, planned, mirror.Applied())
    assert ledger.mirror_links(cfg)["c2"] == ("r902", "ISRC00002")
    assert "r2" not in _refused(world, "Techno", "Techno Low")
    assert world.held("Techno Low") == ["r1", "r902"]


def _rematch(run: str = "2026-12-21T10:00:00Z-u1161") -> account_mirror.Run:
    return account_mirror.Run(run_id=run, record=True, rematch=True)


def test_rematch_asks_a_landed_withdrawn_row_by_its_isrc_never_its_landing(world, monkeypatch):
    """Round one's finding: --rematch read the landing's withdrawn track again and planned its add."""
    monkeypatch.setattr(account_mirror, "landed_tracks", lambda _cfg: {"c2": "r2"})
    _refused_once(world, 2)
    _withdraw(world, 2, now=None)
    _plan(world, _shown())
    matched = len(world.account.matches)
    item = _low(_plan(world, _rematch()))
    assert item["withdrawn, unmatched"] == 1 and item["add"] == 0
    assert [one["identity"] for one in world.account.matches[matched:]] == ["c2"]
    assert ledger.mirror_misses(world.cfg)["c2"][0].startswith(mirror.NO_RELEASE)
    # AND A RELEASE PUT BACK SINCE IS FOUND BY THE SAME QUESTION.
    world.account.catalog["c2"] = "r902"
    item = _low(_plan(world, _rematch("2026-12-22T10:00:00Z-u1161")))
    assert item["withdrawn, matched again"] == 1 and item["add"] == 1


def test_a_landed_withdrawn_row_edited_since_is_asked_again_not_given_its_landing(world, monkeypatch):
    monkeypatch.setattr(account_mirror, "landed_tracks", lambda _cfg: {"c2": "r2"})
    _refused_once(world, 2)
    _withdraw(world, 2, now=None)
    _plan(world, _shown())
    world.mirror(single("Techno", "Techno Low", row(1), mirror.Row("c2", "Title 2 (Edit)", "Artist 2", "ISRC00002")))
    item = _low(_plan(world, _shown("2026-12-20T10:00:00Z-u1161")))
    assert item["withdrawn, unmatched"] == 1 and item["add"] == 0


def test_a_rematch_onto_another_track_found_withdrawn_this_run_is_no_current_release(world):
    _refused_once(world, 2, 3, low=(1, 2, 3))
    world.account.withdrawn.update({"r2", "r3"})
    world.account.catalog["c2"] = "r902"
    world.account.catalog["c3"] = "r2"
    item = _low(_plan(world, _shown()))
    assert item["withdrawn, matched again"] == 1 and item["withdrawn, unmatched"] == 1
    assert item["add"] == 1


def test_an_apply_with_no_recorded_plan_drops_the_withdrawn_link_before_it_remembers_the_miss(world):
    _refused_once(world, 2)
    _withdraw(world, 2, now=None)
    # A FOLDER WITH SOMETHING TO WRITE, so the run's apply records every row it read.
    world.mirror(folder("Techno", Low=(1, 2)), folder("House", Low=(3,)))
    world.run()
    assert "c2" not in ledger.mirror_links(world.cfg)
    assert ledger.mirror_misses(world.cfg)["c2"][0].startswith(mirror.NO_RELEASE)


def test_rematch_whose_isrc_still_names_the_withdrawn_track_is_no_current_release(world, monkeypatch):
    """Round two's finding: the ISRC lookup can name the withdrawn track itself, once it is off the refused record."""
    monkeypatch.setattr(account_mirror, "landed_tracks", lambda _cfg: {"c2": "r2"})
    _refused_once(world, 2)
    world.account.withdrawn.add("r2")
    first = _low(_plan(world, _shown()))
    assert first["withdrawn, unmatched"] == 1
    item = _low(_plan(world, _rematch()))
    assert item["withdrawn, unmatched"] == 1 and item["add"] == 0
    assert "withdrawn, matched again" not in item
    assert "c2" not in ledger.mirror_links(world.cfg)
    assert ledger.mirror_misses(world.cfg)["c2"][0] == f"{mirror.NO_RELEASE}: {mirror.UNPLAYABLE}"


def test_a_current_release_the_provider_will_not_play_is_no_current_release(world):
    _refused_once(world, 2)
    _withdraw(world, 2, now="r902")
    world.account.withdrawn.add("r902")
    item = _low(_plan(world, _shown()))
    assert item["withdrawn, unmatched"] == 1 and item["add"] == 0
    assert world.account.offers_asked == ["r2", "r902"]


def test_a_remembered_withdrawn_row_whose_candidates_could_not_be_read_is_not_counted_withdrawn(world):
    _refused_once(world, 2)
    _withdraw(world, 2, now=None)
    _plan(world, _shown())
    world.account.reasons["c2"] = f"one release: {mirror.UNREAD}"
    item = _low(_plan(world, _rematch()))
    assert "withdrawn, unmatched" not in item and item["add"] == 0
    assert ledger.mirror_misses(world.cfg)["c2"][0].startswith(mirror.NO_RELEASE)


def test_two_rows_linked_to_one_withdrawn_track_cost_one_read_of_it(world):
    """The mutation table's zero: the run's cache, which one row read in many playlists cannot show."""
    world.account.catalog["c4"] = "r2"
    _refused_once(world, 2, low=(1, 2, 4))
    world.account.withdrawn.add("r2")
    world.account.catalog.update({"c2": "r902", "c4": "r902"})
    item = _low(_plan(world, _shown()))
    assert item["withdrawn, matched again"] == 2
    assert world.account.offers_asked == ["r2", "r902"]
