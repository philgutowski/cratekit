"""U1139: a pass's owned in full list names only playlists that owe a mark or a twin.

The pass names each playlist taken with every track already owned (U1116).
A set export is never one, a playlist whose twin the pass's own landing plans
is left out with why while that landing waits at its gate, and one listed and
left by three passes in a row is named as left with no command until
something about it changes. An unmarked, untwinned custom playlist is listed
with both commands, as before.
"""

from __future__ import annotations

import json

import pytest

from cratekit.cli import sync_land
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import land_native
from cratekit.sync import mark_record, owned_left
from tests._sync_builders import exited
from tests.acquire_fakes import Landing
from tests.cli_drive import drive
from tests.test_owned_whole import INSTRUMENTAL, _owned_pass
from tests.test_sync_all import _playlist, bind_playlists
from tests.test_sync_held_back import _owned, _tracks
from tests.test_sync_land import _check, _gate, _refused, _summary
from tests.test_sync_land import machine as machine  # noqa: PLC0414 - the fixture
from tests.test_sync_land import tail as tail  # noqa: PLC0414 - the fixture
from tests.test_sync_mark import fresh_cache as fresh_cache  # noqa: PLC0414 - autouse

WARMUP = "Warmup"


def _again(monkeypatch) -> dict:
    bind_playlists(monkeypatch, (_playlist("pl-z", INSTRUMENTAL), _tracks("701", "702")))
    return exited(drive(["sync", "land"]))


def _names(envelope: dict, key: str = sync_land.OWNED_KEY) -> list[str]:
    return [row["playlist"] for row in _summary(envelope).get(key) or ()]


# ---------------------------------------------------------------------------
# A set export is never owed a twin
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("released", [False, True])
def test_a_set_export_with_every_track_owned_is_not_listed(machine, monkeypatch, tail, released):
    cfg, _script = machine
    assert _names(exited(_owned_pass(cfg, monkeypatch))) == ["pl-z"]
    # FILED BY THE SET ARCHIVE AFTER ITS PASS, held as taken by its record alone.
    record = mark_record.MarkRecord(cfg)
    record.take([
        mark_record.Taken(
            playlist_id="pl-z", name=INSTRUMENTAL, by="a-pass", how=mark_record.BY_SET,
            at="2026-01-01T00:00:00Z",
        )
    ])
    if released:
        # LET GO BY AN UNMARK, it is still the set archive's.
        with record._locked():
            entries, taken = record._read()
            record._write(entries, [
                mark_record.Taken(**{**one.to_json(), "released": "2026-01-02T00:00:00Z"})
                for one in taken
            ])
    envelope = _again(monkeypatch)
    assert sync_land.OWNED_KEY not in _summary(envelope)


def test_a_playlist_crate_export_made_is_not_listed(machine, monkeypatch, tail):
    from cratekit.modules.outbound import ledger

    cfg, _script = machine
    assert _names(exited(_owned_pass(cfg, monkeypatch))) == ["pl-z"]
    # A SET COPY IN EXPORTS, recorded by the export ledger and never under sets.
    monkeypatch.setattr(ledger, "exported_playlist_ids", lambda cfg: frozenset({"pl-z"}))
    assert sync_land.OWNED_KEY not in _summary(_again(monkeypatch))


def test_the_twin_verb_keeps_a_set_export_and_an_export(machine):
    from cratekit.sync import twins_cli

    cfg, _script = machine
    assert "pl-s" not in twins_cli.kept(cfg)
    mark_record.MarkRecord(cfg).take([
        mark_record.Taken(
            playlist_id="pl-s", name="A Set", by="a-pass", how=mark_record.BY_SET,
            at="2026-01-01T00:00:00Z",
        ),
        mark_record.Taken(
            playlist_id="pl-p", name="A Pass", by="a-pass", how=mark_record.BY_PASS,
            at="2026-01-01T00:00:00Z",
        ),
    ])
    kept = twins_cli.kept(cfg)
    assert "pl-s" in kept and "pl-p" not in kept


def test_a_playlist_another_verb_took_is_still_listed_for_its_twin(machine, monkeypatch, tail):
    cfg, _script = machine
    exited(_owned_pass(cfg, monkeypatch))
    mark_record.MarkRecord(cfg).take([
        mark_record.Taken(
            playlist_id="pl-z", name=INSTRUMENTAL, by="a-pass", how=mark_record.BY_PASS,
            at="2026-01-01T00:00:00Z",
        )
    ])
    (row,) = _summary(_again(monkeypatch))[sync_land.OWNED_KEY]
    assert row["marked"] and row["commands"] == [f"crate sync twins --job {row['job']}"]


def test_an_unmarked_untwinned_playlist_is_listed_with_both_commands(machine, monkeypatch, tail):
    cfg, _script = machine
    (row,) = _summary(exited(_owned_pass(cfg, monkeypatch)))[sync_land.OWNED_KEY]
    assert row["commands"] == [
        f"crate sync mark --job {row['job']}", f"crate sync twins --job {row['job']}"]
    assert sync_land.LEFT_KEY not in _summary(exited(_owned_pass(cfg, monkeypatch)))


# ---------------------------------------------------------------------------
# A twin the pass's own landing plans
# ---------------------------------------------------------------------------


def _landing_pass(cfg, monkeypatch, tail, script, fact: str) -> dict:
    """Instrumental Tracks owned whole and Warmup to land, the landing waiting with ``fact``."""
    script.landings["101"] = Landing(kind="lossless")
    _owned(cfg, "701", "702")
    bind_playlists(
        monkeypatch,
        (_playlist("pl-z", INSTRUMENTAL), _tracks("701", "702")),
        (_playlist("pl-a", WARMUP), _tracks("101")),
    )
    shown = {"shown": {"custom playlist twins": fact}} if fact else {}
    tail.landing = lambda _argv: _refused(_gate("land-run", **shown), outcome="blocked")
    return exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)


def test_a_playlist_the_landing_twins_is_left_out_with_why(machine, monkeypatch, tail):
    cfg, script = machine
    envelope = _landing_pass(
        cfg, monkeypatch, tail, script, f"2026 / {WARMUP}; 2026 / {INSTRUMENTAL}")
    summary = _summary(envelope)
    assert sync_land.OWNED_KEY not in summary
    (row,) = summary[sync_land.LANDING_KEY]
    assert row["playlist"] == "pl-z" and row["commands"] == [f"crate sync mark --job {row['job']}"]
    said = _check(envelope, sync_land.OWNED_LANDING)["detail"]
    assert INSTRUMENTAL in said and "this pass's landing" in said
    # THE EARLIER ROW IS SAID NO MORE, so nothing still offers its twin command.
    with pytest.raises(ValueError):
        _check(envelope, sync_land.OWNED)


def test_a_row_of_an_earlier_pass_stays_listed_beside_a_later_landing(machine, monkeypatch, tail):
    cfg, script = machine
    assert _names(exited(_owned_pass(cfg, monkeypatch))) == ["pl-z"]
    envelope = _landing_pass(
        cfg, monkeypatch, tail, script, f"2026 / {WARMUP}; 2026 / {INSTRUMENTAL}")
    assert _names(envelope) == ["pl-z"]
    assert sync_land.LANDING_KEY not in _summary(envelope)


def test_with_pairs_a_playlist_the_landing_twins_gets_its_mark_gate_and_no_twin_run(
    machine, monkeypatch, tail
):
    from cratekit.cli import sync_owned_step
    from tests.test_sync_land_owned_gates import Stand, _dispatched

    cfg, script = machine
    script.landings["101"] = Landing(kind="lossless")
    _owned(cfg, "701", "702")
    bind_playlists(
        monkeypatch,
        (_playlist("pl-z", INSTRUMENTAL), _tracks("701", "702")),
        (_playlist("pl-a", WARMUP), _tracks("101")),
    )
    fact = {"shown": {"custom playlist twins": f"2026 / {WARMUP}; 2026 / {INSTRUMENTAL}"}}
    tail.landing = lambda _argv: _refused(_gate("land-run", **fact), outcome="blocked")
    Stand(monkeypatch, tail)
    envelope = exited(drive(["sync", "land", "--pairs"]), ExitCode.PENDING_HUMAN)
    planned = _summary(envelope)[sync_owned_step.SUMMARY_KEY]
    assert [one["verb"] for one in planned] == [sync_owned_step.MARK]
    assert _dispatched(tail, "twins") == []


@pytest.mark.parametrize(
    "fact",
    ["", f"2026 / {WARMUP}", f"{INSTRUMENTAL} gets none: the year folder is not one"],
)
def test_a_playlist_the_landing_gives_no_twin_stays_listed(machine, monkeypatch, tail, fact):
    cfg, script = machine
    envelope = _landing_pass(cfg, monkeypatch, tail, script, fact)
    summary = _summary(envelope)
    assert _names(envelope) == ["pl-z"]
    assert sync_land.LANDING_KEY not in summary


def test_the_screens_twin_line_reads_back_as_written():
    from cratekit.sync import twins

    folder = twins.Folder(year="2026", name="2026", folder_id="f1")
    planned = (
        twins.LandingTwin("a", "DOWNLOADED Night Drive", "Night Drive", folder, twins.CREATE),
        twins.LandingTwin("b", "Morning", "Morning", folder, twins.LEFT, why="taken"),
        twins.LandingTwin("c", "x / Night Drive", "x / Night Drive", folder, twins.CREATE),
    )
    fact = land_native.twin_facts(planned)
    assert land_native.twin_planned(fact, "DOWNLOADED Night Drive")
    assert land_native.twin_planned(fact, "x / Night Drive")
    assert not land_native.twin_planned(fact, "Morning")
    assert not land_native.twin_planned(fact, "Drive")
    assert not land_native.twin_planned("", "Morning")
    # TWO ACCOUNT PLAYLISTS ONE TWIN NAME, one made and one not: unknown which.
    both = land_native.twin_facts((
        twins.LandingTwin("d", "Warmup", "Warmup", folder, twins.CREATE),
        twins.LandingTwin("e", "DOWNLOADED Warmup", "Warmup", folder, twins.LEFT, why="taken"),
    ))
    assert not land_native.twin_planned(both, "Warmup")


# ---------------------------------------------------------------------------
# Listed and left by three passes in a row
# ---------------------------------------------------------------------------


def test_a_playlist_left_by_three_passes_is_named_as_left_with_no_command(
    machine, monkeypatch, tail
):
    cfg, _script = machine
    passes = [exited(_owned_pass(cfg, monkeypatch))] + [_again(monkeypatch) for _ in range(2)]
    assert [_names(one) for one in passes] == [["pl-z"]] * owned_left.LEFT_AFTER
    fourth = _again(monkeypatch)
    summary = _summary(fourth)
    assert sync_land.OWNED_KEY not in summary
    (row,) = summary[sync_land.LEFT_KEY]
    assert (row["playlist"], row["commands"]) == ("pl-z", [])
    said = _check(fourth, sync_land.OWNED_LEFT)
    assert said["status"] == "info" and INSTRUMENTAL in said["detail"]
    assert all(c["key"] != "sync.land.owned" for c in fourth["data"]["checks"])
    assert _names(_again(monkeypatch), sync_land.LEFT_KEY) == ["pl-z"]


def test_a_left_playlist_that_changes_is_offered_its_commands_again(machine, monkeypatch, tail):
    from cratekit.modules.outbound import pairs

    cfg, _script = machine
    exited(_owned_pass(cfg, monkeypatch))
    for _ in range(owned_left.LEFT_AFTER):
        _again(monkeypatch)
    pairs.PairStore(cfg).mark("pl-z", "99", name=INSTRUMENTAL, twin=True, on_hold={})
    (row,) = _summary(_again(monkeypatch))[sync_land.OWNED_KEY]
    assert row["paired"] and row["commands"] == [f"crate sync mark --job {row['job']}"]


def test_the_same_pass_read_again_counts_once(machine, monkeypatch, tail):
    rows = [{"playlist": "p", "job": "j", "marked": False, "paired": False, "tracks": 2}]
    for _ in range(5):
        found = owned_left.split(rows, library="v", pass_key="run-1")
    assert [one["playlist"] for one in found.listed] == ["p"] and found.left == ()


def test_a_pass_that_lists_it_no_more_starts_it_over(machine):
    rows = [{"playlist": "p", "job": "j", "marked": False, "paired": False, "tracks": 2}]
    for key in ("r1", "r2", "r3"):
        owned_left.split(rows, library="v", pass_key=key)
    owned_left.split([], library="v", pass_key="r4")
    assert owned_left.split(rows, library="v", pass_key="r5").left == ()


def test_each_library_counts_its_own(machine):
    rows = [{"playlist": "p", "job": "j", "marked": False, "paired": False, "tracks": 2}]
    for key in ("r1", "r2", "r3"):
        owned_left.split(rows, library="v", pass_key=key)
    assert owned_left.split(rows, library="w", pass_key="r4").left == ()
    assert len(owned_left.split(rows, library="v", pass_key="r4").left) == 1


@pytest.mark.parametrize("text", ["not json", json.dumps({"schema": 99, "libraries": {}}), "[]"])
def test_an_unreadable_record_lists_everything_and_says_so(machine, monkeypatch, tail, text):
    cfg, _script = machine
    path = owned_left.path_for()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    for _ in range(owned_left.LEFT_AFTER + 1):
        envelope = exited(_owned_pass(cfg, monkeypatch))
        assert _names(envelope) == ["pl-z"]
    said = _check(envelope, sync_land.OWNED_LEFT)
    assert said["status"] == "warn" and "could not be read" in said["detail"]
    assert path.read_text(encoding="utf-8") == text, "an unreadable record was overwritten"


def test_no_pass_key_lists_everything_and_keeps_nothing(machine):
    rows = [{"playlist": "p", "job": "j", "marked": False, "paired": False, "tracks": 2}]
    for _ in range(5):
        assert owned_left.split(rows, library="v", pass_key="").left == ()
    assert not owned_left.path_for().exists()


def test_a_paired_row_is_never_read_as_twinned_by_the_landing():
    from types import SimpleNamespace

    report = sync_land._report(None)
    rows = [
        {"playlist": "pl-p", "name": "DOWNLOADED Foo", "job": "j1", "pass": "P1",
         "tracks": 2, "marked": False, "paired": True,
         "commands": ["crate sync mark --job j1"]},
    ]
    report.summary[sync_land.OWNED_KEY] = rows
    stop = SimpleNamespace(
        argv=["intake", "land", "f", "--pass", "P1"],
        cause=SimpleNamespace(detail={"shown": {"custom playlist twins": "2026 / Foo"}}),
    )
    sync_land._owned_at_landing(report, stop)
    assert report.summary[sync_land.OWNED_KEY] == rows
    assert sync_land.LANDING_KEY not in report.summary
