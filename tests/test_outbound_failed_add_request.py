"""R-2996: a write of several requests keeps what the earlier ones landed when a later one fails. D1 applies."""

from __future__ import annotations

import pytest

from cratekit.core import jobs
from cratekit.core.cause import CratekitError
from cratekit.modules.outbound import adds, tidal_account
from tests.test_outbound_export_batches import cfg as cfg  # noqa: PLC0414 - fixture
from tests.test_outbound_failed_add_read_back import FAULTS, ceiling
from tests.test_outbound_order import _adapter
from tests.test_outbound_unconfirmed_adds import HELD
from tests.test_outbound_workers import installed as installed  # noqa: PLC0414 - fixture
from tests.test_sync_pair_failed_add_request import Dropping, DroppingClient

LANDS = pytest.mark.parametrize("lands", (True, False), ids=("landed", "not-landed"))


@pytest.fixture
def provider(monkeypatch) -> Dropping:
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 2)
    monkeypatch.setattr(tidal_account, "REMOVE_CHUNK", 2)
    return Dropping(HELD)


@pytest.fixture
def remote(cfg, provider):
    return _adapter(cfg, provider, client=DroppingClient)


@FAULTS
@LANDS
def test_an_add_whose_later_request_fails_keeps_what_the_earlier_ones_named(
    provider, remote, fault, reason, lands
):
    """The failed request's tracks, the ones never asked and one an answer left out are not known."""
    provider.unsaid = {"t2"}
    provider.fails(fault, lands=lands, add=2)
    kept: list[adds.Added] = []
    asked = ("other-0", "t1", "t2", "t3", "t4", "t5")
    with pytest.raises(CratekitError) as stopped:
        adds.add(remote, "mine", asked, kept.append)
    assert kept == [adds.Added(landed=("other-0", "t1"), unconfirmed=("t2", "t3", "t4", "t5"))]
    cause = stopped.value.cause
    assert (type(stopped.value), cause.reason) == (jobs.Parked if fault is ceiling else CratekitError, reason)
    assert "whether 4 track(s) were added is not known" in cause.message
    assert remote.playlist_tracks("mine") == (*HELD, "t1") and remote.writes_left("mine") is None


@FAULTS
@LANDS
def test_an_add_whose_first_request_fails_says_nothing_of_any_track(provider, remote, fault, reason, lands):
    provider.fails(fault, lands=lands, add=1)
    kept: list[adds.Added] = []
    with pytest.raises(CratekitError) as stopped:
        adds.add(remote, "mine", ("other-0", "t1", "t2", "t3"), kept.append)
    assert kept == [] and remote.unconfirmed("mine") == ()
    assert stopped.value.cause.reason == reason and "is not known" not in stopped.value.cause.message


@FAULTS
@LANDS
def test_a_removal_says_what_its_finished_requests_took_off(provider, remote, fault, reason, lands):
    provider.fails(fault, lands=lands, remove=2)
    with pytest.raises(CratekitError) as stopped:
        remote.remove_tracks("mine", ("other-1", "other-3", "other-5"))
    assert stopped.value.cause.reason == reason
    assert remote.taken_off("mine") == ("other-1", "other-3")
    # A removal that fails at its first request says none, whatever the one before it took.
    provider.fails(fault, lands=False, remove=1)
    with pytest.raises(CratekitError):
        remote.remove_tracks("mine", ("other-7",))
    assert remote.taken_off("mine") == ()


@FAULTS
@LANDS
def test_a_removal_says_what_every_finished_request_took_off(provider, remote, fault, reason, lands):
    """Two requests landed before the third failed, and the second's tracks join the first's."""
    provider.fails(fault, lands=lands, remove=3)
    with pytest.raises(CratekitError) as stopped:
        remote.remove_tracks("mine", ("other-1", "other-2", "other-3", "other-5", "other-7"))
    assert stopped.value.cause.reason == reason
    assert remote.taken_off("mine") == ("other-1", "other-2", "other-3", "other-5")


def test_a_track_listed_twice_is_off_once_both_are(provider, remote, monkeypatch):
    monkeypatch.setattr(tidal_account, "REMOVE_CHUNK", 1)
    provider.members.append("other-1")
    provider.count = len(provider.members)
    provider.fails(ceiling, lands=False, remove=2)
    with pytest.raises(jobs.Parked):
        remote.remove_tracks("mine", ("other-1",))
    assert provider.members.count("other-1") == 1 and remote.taken_off("mine") == ()
