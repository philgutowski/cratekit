"""U1219: ``crate sync land --pairs`` plans the twins' moves while only a word is mapped."""

from __future__ import annotations

from dataclasses import replace
from types import MappingProxyType, SimpleNamespace

from cratekit.cli import sync_night
from cratekit.core import config
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_sync_land import _summary
from tests.test_sync_land import machine as machine  # noqa: PLC0414 - the fixture
from tests.test_sync_land import tail as tail  # noqa: PLC0414 - the fixture
from tests.test_sync_land_owned_gates import _owned_whole
from tests.test_sync_land_twin_moves import ARGV, GATE, KEY, RUN
from tests.test_sync_land_twin_moves import moves as moves  # noqa: PLC0414 - the fixture
from tests.test_sync_mark import fresh_cache as fresh_cache  # noqa: PLC0414 - autouse


def test_a_pass_leaves_the_move_waiting_while_a_word_alone_is_mapped(moves, monkeypatch):
    cfg, calls, _answers = moves
    worded = replace(cfg, outbound=replace(
        cfg.outbound, twin_name_homes=MappingProxyType({"guest": "GUEST"})))
    assert not worded.outbound.twin_homes
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: worded)
    _owned_whole(worded, monkeypatch)
    said = _summary(exited(drive(["sync", "land", "--pairs"])))[KEY]
    assert (said["state"], said["gate"], said["run"]) == ("waiting", GATE, RUN)
    assert calls[0] == ARGV


def test_the_nights_line_says_home_for_a_word_and_folder_as_before_without_one(moves, monkeypatch):
    cfg, _calls, _answers = moves
    firing = SimpleNamespace(fields={
        "twin_moves_state": "waiting", "twin_moves_run": RUN, "twin_moves_gate": GATE})
    ending = f"changed wait to move at {GATE} under run {RUN}, nothing answered"
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: cfg)
    assert sync_night._move_words(firing) == f"; twins whose folder {ending}"
    worded = replace(cfg, outbound=replace(
        cfg.outbound, twin_name_homes=MappingProxyType({"guest": "GUEST"})))
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: worded)
    assert sync_night._move_words(firing) == f"; twins whose home {ending}"
