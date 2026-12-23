"""U1205: a playlist taken by hand records its account name, so ``--jobs`` works on its job.

EVERY JOB HERE IS QUEUED THROUGH THE VERB, ``crate intake playlist URL``, over a
fake account, never built by the test: U1171's tests built theirs with a name no
verb recorded, and were green. An old job is the verb's own less that name.
Every playlist and track name is made up. D1 applies.
"""

from __future__ import annotations

import json

import pytest

from cratekit.core import config, jobs, session
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import account_playlists, batch_name
from cratekit.intake import cli as intake_cli
from cratekit.label import catalogue
from cratekit.organize import mirror_downloads
from cratekit.sync import pair_model, pair_read, playlists, removed
from tests.cli_drive import drive
from tests.intake.test_workers import Track
from tests.label_fakes import FakeCatalogue, FakePagedPlaylist, catalogue_factory
from tests.test_inbox_refill import offline as offline  # noqa: PLC0414
from tests.test_inbox_rotate import _two_acts as _gated
from tests.test_inbox_split import (
    BATCH_PLAYLIST,
    CUTS,
    WARMUP,
    _entries,
    _inbox,
    _landed,
    _live,
    _playlist_id,
    _refused,
    _shape,
    _split,
    _split_verb,
    _sql,
)
from tests.test_intake_land_account_playlists_native import PASS, _owned, _stage
from tests.test_intake_land_account_playlists_native import (
    pinned_day as pinned_day,  # noqa: PLC0414
)
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414
from tests.test_intake_land_native import silence as silence  # noqa: PLC0414

WARM_ID = "0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"
CUTS_ID = "1a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"
#: As a person pastes it: the share link's query, and the identifier in capitals.
WARM_URL = f"https://tidal.com/playlist/{WARM_ID.upper()}?u"
CUTS_URL = f"https://tidal.com/playlist/{CUTS_ID}"
LISTED = {
    WARM_URL: ("Held1", "New1", "Held2", "New2", "Held3"),
    CUTS_URL: ("New1", "Held1"),
}
MINE = {WARM_ID: "Sunset Warmup", CUTS_ID: "Deep Cuts"}
LAND_GATE = "intake.land.native"


def _account(monkeypatch, names: dict[str, str], fake: FakeCatalogue | None = None) -> FakeCatalogue:
    """The account listing ``names`` as its own, every playlist of ``LISTED`` readable by URL."""
    fake = fake or FakeCatalogue()
    fake.playlists = {
        url: FakePagedPlaylist([Track(f"tid-{one}", "Probe", one) for one in titles])
        for url, titles in LISTED.items()
    }
    fake.account = [catalogue.AccountPlaylist(one, name, 2) for one, name in names.items()]
    monkeypatch.setattr(catalogue, "resolve", catalogue_factory(fake))
    return fake


def _taken(*urls: str) -> list[str]:
    """``crate intake playlist URL`` for each, then its job run to the end."""
    found = []
    for url in urls:
        code, queued = drive(["intake", "playlist", url])
        assert code == int(ExitCode.OK), queued
        code, ran = drive(["intake", "playlist", "--job", queued["data"]["job_id"]])
        assert code == int(ExitCode.OK) and ran["data"]["state"] == "succeeded", ran
        found.append(queued["data"]["job_id"])
    return found


def _named_on(job_id: str) -> str | None:
    with jobs.open_store() as store:
        return jobs.get(store, job_id).payload.get(intake_cli.PLAYLIST_NAME)


def _unnamed(*job_ids: str) -> None:
    """The jobs as a build before U1205 queued them: the verb's own, less the name."""
    with jobs.open_store() as store:
        for job_id in job_ids:
            payload = dict(jobs.get(store, job_id).payload)
            del payload[intake_cli.PLAYLIST_NAME]
            with store.immediate() as conn:
                conn.execute(
                    "UPDATE jobs SET payload = ? WHERE job_id = ?",
                    (json.dumps(payload, sort_keys=True), job_id),
                )


@pytest.fixture
def taken(native_library, silence, monkeypatch):
    """Two playlists taken by hand through the verb, their two new files staged."""
    cfg, root_id = native_library
    _owned(cfg, silence, ("Held1", "Held2", "Held3"))
    fake = _account(monkeypatch, MINE)
    ids = _taken(WARM_URL, CUTS_URL)
    for title in ("New1", "New2"):
        _stage(cfg, silence, title)
    fake.account_listings = 0
    return cfg, root_id, ids, fake


def _asks(verb: list[str]) -> dict:
    """The gate ``verb`` stops at, as it is shown."""
    code, asked = drive(verb)
    assert code == int(ExitCode.DECISION_REQUIRED), asked
    return asked["cause"]["detail"]["shown"]


def _land(ids: list[str]) -> list[str]:
    return ["intake", "land", "--jobs", *ids]


# ── the name, recorded at the queue ────────────────────────────────────────


def test_jobs_queued_by_the_verb_land_by_their_account_names_and_ask_no_account(taken):
    cfg, root_id, ids, fake = taken
    assert [_named_on(one) for one in ids] == ["Sunset Warmup", "Deep Cuts"]
    assert account_playlists.ASKED_FACT not in _asks(_land(ids))
    _landed(_land(ids))
    inbox = _inbox(cfg, root_id)
    assert inbox[WARMUP] == ["Held1", "New1", "Held2", "New2", "Held3"]
    assert inbox[CUTS] == ["New1", "Held1"]
    assert BATCH_PLAYLIST not in inbox
    assert fake.account_listings == 0
    # THE ACCOUNT'S IDENTIFIER, never the URL typed, so sync pair and the twins find it.
    assert _shape(_entries(cfg)) == [
        {"name": WARMUP, "account": WARM_ID, "pass": "", "job": ids[0]},
        {"name": CUTS, "account": CUTS_ID, "pass": "", "job": ids[1]},
    ]
    found, unread = pair_read.landed_inbox_playlists(cfg)
    assert not unread and found == {
        WARM_ID: frozenset({_playlist_id(cfg, root_id, WARMUP)}),
        CUTS_ID: frozenset({_playlist_id(cfg, root_id, CUTS)}),
    }
    # AND A RERUN reads its own record by the same identifier.
    assert account_playlists.mirrored_jobs(cfg, ids) == {WARM_ID, CUTS_ID}


def test_a_batch_already_landed_splits_by_the_names_the_verb_recorded(taken, offline):
    cfg, root_id, ids, fake = taken
    _landed(["intake", "land"])
    _acted, shown = _split(ids)
    inbox = _inbox(cfg, root_id)
    assert inbox[WARMUP] == ["Held1", "New1", "Held2", "New2", "Held3"]
    assert inbox[CUTS] == ["New1", "Held1"]
    assert BATCH_PLAYLIST not in inbox
    assert account_playlists.ASKED_FACT not in shown["cause"]["detail"]["shown"]
    assert fake.account_listings == 0


def test_favorites_records_no_name_and_the_listing_is_never_asked(cfg_only, monkeypatch):
    fake = _account(monkeypatch, {"favorites": "Hearts", **MINE})
    fake.hearts = [Track("tid-h", "Probe", "Hearted")]
    code, queued = drive(["intake", "playlist", "favorites"])
    assert code == int(ExitCode.OK), queued
    assert _named_on(queued["data"]["job_id"]) is None
    assert fake.account_listings == 0


@pytest.fixture
def cfg_only(native_library) -> config.Config:
    return native_library[0]


def test_a_playlist_the_account_does_not_list_as_its_own_is_queued_with_no_name(
        cfg_only, monkeypatch):
    _account(monkeypatch, {CUTS_ID: "Deep Cuts"})
    code, queued = drive(["intake", "playlist", WARM_URL])
    assert code == int(ExitCode.OK), queued
    assert _named_on(queued["data"]["job_id"]) is None
    assert not [w for w in queued["warnings"] if w["code"] == intake_cli.PLAYLIST_UNNAMED]


def test_an_account_that_will_not_name_it_never_costs_the_queue_its_job(cfg_only, monkeypatch):
    _account(monkeypatch, MINE, Silent())
    code, queued = drive(["intake", "playlist", WARM_URL])
    assert code == int(ExitCode.OK), queued
    assert _named_on(queued["data"]["job_id"]) is None
    (said,) = [w for w in queued["warnings"] if w["code"] == intake_cli.PLAYLIST_UNNAMED]
    assert "no answer today" in said["message"] and "--jobs" in said["message"]


class Silent(FakeCatalogue):
    """An account that lists a playlist's tracks and will not list its playlists."""

    def account_playlists(self):
        raise TimeoutError("no answer today")


# ── the name, read when --jobs names a job that recorded none ──────────────


def test_an_old_job_lands_by_the_name_the_account_gives_shown_on_the_gate(taken):
    cfg, root_id, ids, fake = taken
    named = _asks(_land(ids))
    _unnamed(*ids)
    asked = _asks(_land(ids))
    # ONE LISTING NAMES BOTH, and the plan is the one recorded names make.
    assert fake.account_listings == 1
    assert asked["digest"] == named["digest"]
    assert asked[account_playlists.ASKED_FACT] == [
        f"'Sunset Warmup' for {ids[0]}, which recorded none",
        f"'Deep Cuts' for {ids[1]}, which recorded none",
    ]
    _landed(_land(ids))
    inbox = _inbox(cfg, root_id)
    assert inbox[WARMUP] == ["Held1", "New1", "Held2", "New2", "Held3"]
    assert inbox[CUTS] == ["New1", "Held1"]
    # READ, NEVER WRITTEN onto the job.
    assert [_named_on(one) for one in ids] == [None, None]


def test_an_old_batch_splits_then_refills_by_the_names_the_account_gives(taken, offline):
    cfg, root_id, ids, fake = taken
    _landed(["intake", "land"])
    _unnamed(*ids)
    _acted, asked = _split(ids)
    said = [f"'Sunset Warmup' for {ids[0]}, which recorded none",
            f"'Deep Cuts' for {ids[1]}, which recorded none"]
    assert asked["cause"]["detail"]["shown"][account_playlists.ASKED_FACT] == said
    assert _inbox(cfg, root_id)[WARMUP] == ["Held1", "New1", "Held2", "New2", "Held3"]
    warm = _playlist_id(cfg, root_id, WARMUP)
    _sql(cfg, "UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE PlaylistID = ?", warm)
    refill = ["inbox", "refill", "--jobs", *ids]
    fake.account_listings = 0
    code, rehearsed = drive([*refill, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    assert fake.account_listings == 1
    code, acted, asked = _gated(refill, gate="inbox.refill.approve", answer="apply")
    assert code == int(ExitCode.OK), acted
    assert asked["cause"]["detail"]["shown"][account_playlists.ASKED_FACT] == said
    # ONE LISTING A RUN: the apply takes the plan again and asks nothing.
    assert fake.account_listings == 3
    assert _live(cfg, warm) == ["Held1", "New1", "Held2", "New2", "Held3"]


def test_one_job_named_and_one_not_asks_only_for_the_one(taken):
    cfg, root_id, ids, fake = taken
    _unnamed(ids[1])
    # RENAMED ON THE ACCOUNT SINCE: the recorded name stands, never read again.
    fake.account[0] = catalogue.AccountPlaylist(WARM_ID, "Renamed Since", 2)
    assert _asks(_land(ids))[account_playlists.ASKED_FACT] == [
        f"'Deep Cuts' for {ids[1]}, which recorded none"
    ]
    assert fake.account_listings == 1
    _landed(_land(ids))
    assert {WARMUP, CUTS} <= _inbox(cfg, root_id).keys()


@pytest.mark.parametrize("verb", ["land", "split"])
def test_an_account_that_does_not_answer_keeps_the_refusal_and_says_so(taken, monkeypatch, verb):
    cfg, root_id, ids, _fake = taken
    if verb == "split":
        _landed(["intake", "land"])
    _unnamed(ids[1])
    _account(monkeypatch, MINE, Silent())
    before = _inbox(cfg, root_id)
    refused = _refused(
        _land(ids) if verb == "land" else _split_verb(ids), account_playlists.JOBS_UNUSABLE)
    cause = refused["cause"]
    assert repr(ids[1]) in cause["message"] and "no answer today" in cause["message"]
    assert "could not be asked" in cause["message"]
    assert "does not list it" not in cause["message"]
    assert any("run this again once the account answers" in one
               for one in cause["remediation"]["steps"])
    assert _inbox(cfg, root_id) == before


def test_no_session_keeps_the_refusal_and_the_remedy_is_the_sessions(taken, monkeypatch):
    _cfg, _root_id, ids, _fake = taken
    _unnamed(*ids)

    def no_session(_cfg):
        raise refuse("credential-missing", "no streaming provider session is stored")

    monkeypatch.setattr(catalogue, "resolve", no_session)
    cause = _refused(_land(ids), account_playlists.JOBS_UNUSABLE)["cause"]
    assert "no streaming provider session is stored" in cause["message"]
    assert cause["remediation"]["remedy"] == str(
        refuse("credential-missing", "x").cause.remediation.remedy)


@pytest.mark.parametrize("held,why", [
    ({WARM_ID: "Sunset Warmup"}, "does not list it as its own"),
    ({WARM_ID: "Sunset Warmup", CUTS_ID: "  "}, "gives it no name"),
], ids=["gone", "nameless"])
def test_a_playlist_the_account_no_longer_names_keeps_the_refusal(taken, monkeypatch, held, why):
    cfg, root_id, ids, _fake = taken
    _unnamed(*ids)
    _account(monkeypatch, held)
    before = _inbox(cfg, root_id)
    cause = _refused(_land(ids), account_playlists.JOBS_UNUSABLE)["cause"]
    assert repr(ids[1]) in cause["message"] and CUTS_ID in cause["message"]
    assert why in cause["message"]
    assert any(f"leave {ids[1]} out" in one for one in cause["remediation"]["steps"])
    assert _inbox(cfg, root_id) == before


def test_a_job_that_can_never_be_named_refuses_before_the_account_is_asked(taken):
    _cfg, _root_id, ids, fake = taken
    _unnamed(*ids)
    _refused(_land([*ids, "no-such-job-1"]), account_playlists.JOBS_UNUSABLE)
    assert fake.account_listings == 0


@pytest.mark.parametrize("queued_by", ["account-mirror", "playlist-pair"])
def test_a_job_a_verb_queued_is_never_a_hand_job_and_the_account_is_not_asked(
        taken, queued_by):
    """Round one: the account lists what the mirror keeps, so its job took a name here."""
    cfg, root_id, ids, fake = taken
    tracks = {"tid-New1": {"artist": "Probe", "title": "New1", "ref": "tid-New1"}}
    if queued_by == mirror_downloads.SOURCE_ID:
        (job_id,) = mirror_downloads.write(
            cfg, mirror_downloads.Planned(queue={WARM_ID: ("Sunset Warmup", tracks)}))
    else:
        assert queued_by == pair_model.PAIR_SOURCE
        with jobs.open_store() as store:
            job_id = intake_cli.queue_playlist(
                store, cfg, handler_key="intake.playlist", reference=WARM_ID, tracks=tracks,
                source_id=queued_by, name="Sunset Warmup").job_id
    code, ran = drive(["intake", "playlist", "--job", job_id])
    assert code == int(ExitCode.OK) and ran["data"]["state"] == "succeeded", ran
    before = _inbox(cfg, root_id)
    cause = _refused(_land([ids[1], job_id]), account_playlists.JOBS_UNUSABLE)["cause"]
    assert repr(job_id) in cause["message"] and queued_by in cause["message"]
    assert fake.account_listings == 0
    assert _inbox(cfg, root_id) == before


# ── every other reader of the name ─────────────────────────────────────────


def test_a_named_hand_job_is_still_no_pass_s_job(taken):
    """What tells a pass's job is its run and its source, and the name brings neither."""
    cfg, _root_id, ids, _fake = taken
    _landed(_land(ids))
    with jobs.open_store() as store:
        held = [jobs.get(store, one) for one in ids]
        assert playlists.source_jobs(store, cfg, handler_key="intake.playlist") == ()
        # THE CURSOR reads it as before U1205, by the identifier in its URL.
        assert {playlists.recorded_as(one) for one in held} == {WARM_ID, CUTS_ID}
    assert not [key for one in held for key in ("run_id", "source_id") if key in one.payload]
    assert batch_name.pass_jobs(cfg, PASS) == []
    # sync removed reads a pass's downloads alone.
    assert removed.downloaded(cfg, session.records(cfg)) == ()


def test_job_list_names_a_hand_job_by_its_account_name(taken):
    _cfg, _root_id, ids, _fake = taken
    code, shown = drive(["job", "show", ids[0]])
    assert code == int(ExitCode.OK), shown
    assert "Sunset Warmup" in json.dumps(shown["data"])
