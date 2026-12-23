"""U57: the two queued intake verbs, driven through the real dispatcher.

A set queues one item per identified track, a playlist one per provider row,
and the worker resolves each frozen track against the frozen library into a
report of owned, offered or missing, never acquired. Recognition goes through
the fake carver and transport, the playlist through the label fakes. D1 applies.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from cratekit.acquire import listing, match
from cratekit.cli import handlers, registry
from cratekit.cli import jobs as cli_jobs
from cratekit.core import config, jobs, review, secrets
from cratekit.core.cause import CratekitError, Outcome, refuse
from cratekit.core.exit_codes import ExitCode, Remedy
from cratekit.intake import acrcloud, recognize
from cratekit.intake import cli as intake_cli
from cratekit.label import catalogue
from tests._containers import tagged_container
from tests.cli_drive import drive, drive_human
from tests.intake.test_recognition import FakeCarver, FakeTransport, hit, miss
from tests.label_fakes import (
    PROTOCOL_METHODS,
    FakeCatalogue,
    FakePagedPlaylist,
    StalePlaylist,
    StrictCatalogue,
    UnreadableCatalogue,
    catalogue_factory,
)
from tests.test_config import valid_data

SET_KEY = "intake.set"
PLAYLIST_KEY = "intake.playlist"
OK = int(ExitCode.OK)
OK_OR_ASKED = (OK, int(ExitCode.PENDING_HUMAN))
THREE_TRACKS = "Aurora Bloom - Sun Path\nNova Reef - Tide\nMira Vale - Glass Hour\n"
OFFERED_LINE = "  offered: 1 held in another version, offered for review; see: crate review list"

# Fixtures and helpers


def _configure(library: Path, **recognition) -> config.Config:
    data = valid_data(library, profile={"name": "full"}, **recognition)
    built = config.from_dict(data)
    config.save(built)
    config.reset_cache()
    return built


def _recognition(library: Path, **section) -> config.Config:
    return _configure(library, recognition=section)


@pytest.fixture
def library(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "library"
    (root / "Music").mkdir(parents=True)
    (root / "db").mkdir(parents=True)
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(root))
    return root


@pytest.fixture
def cfg(library) -> config.Config:
    """A configured machine. This is the configuration a job freezes."""
    return _configure(library)


@pytest.fixture
def recognised(monkeypatch, tmp_path):
    """Recognition READY through fakes, with a ledger of this test's own. Returns the transport."""
    secrets.set(str(secrets.Credential.IDENTIFY_KEY), "k-1")
    secrets.set(str(secrets.Credential.IDENTIFY_SIGNING_KEY), "s-1")
    monkeypatch.setattr(recognize.binaries, "find", lambda name: f"/usr/bin/{name}")
    transport = FakeTransport()
    monkeypatch.setattr(acrcloud, "http_transport", transport)
    monkeypatch.setattr(acrcloud, "FfmpegCarver", lambda: FakeCarver(85.0))
    ledger = acrcloud.Ledger(path=tmp_path / "usage.json", lock_path=tmp_path / "usage.lock")
    monkeypatch.setattr(acrcloud, "Ledger", lambda: ledger)
    transport.ledger = ledger
    return transport


def recording(library: Path, name: str = "set.mp3") -> Path:
    path = library / name
    path.write_bytes(b"ID3")
    return path


def owned(library: Path, name: str) -> Path:
    """One file the library holds, named the way the index reads a name."""
    path = library / "Music" / name
    path.write_bytes(b"")
    return path


def three_tracks(transport: FakeTransport) -> None:
    """An 85 second recording is three chunks; script three different tracks."""
    transport.answers[:] = [
        hit("Aurora Bloom", "Sun Path", isrc="X1"),
        hit("Nova Reef", "Tide", isrc="X2"),
        hit("Mira Vale", "Glass Hour", isrc="X3"),
    ]


def queued_set(path: Path) -> tuple[str, dict]:
    envelope = ok(drive(["intake", "set", str(path)]))
    return envelope["data"]["job_id"], envelope


def queued_three(transport: FakeTransport, library: Path) -> tuple[str, dict]:
    three_tracks(transport)
    return queued_set(recording(library))


def identify(path: Path, *extra: str) -> tuple[int, dict]:
    return drive(["intake", "identify", str(path), *extra])


def fresh(library: Path, verb: str = "set") -> tuple[int, dict]:
    return drive(["intake", verb, str(recording(library))])


def ok(driven: tuple[int, dict]) -> dict:
    code, envelope = driven
    assert code == OK, envelope
    return envelope


def refused(driven: tuple[int, dict], exit_code: ExitCode, reason: str) -> dict:
    code, envelope = driven
    assert code == int(exit_code), envelope
    assert envelope["cause"]["reason"] == reason
    return envelope


def resume_argv(job_id: str) -> list[str]:
    with jobs.open_store() as store:
        return cli_jobs.argv_for(jobs.get(store, job_id))


def items_of(job_id: str) -> tuple[jobs.Item, ...]:
    with jobs.open_store() as store:
        return jobs.items(store, job_id)


def states(job_id: str) -> dict[str, jobs.ItemState]:
    return {item.item_id: item.state for item in items_of(job_id)}


def job_of(job_id: str) -> jobs.Job:
    with jobs.open_store() as store:
        return jobs.get(store, job_id)


def enqueue(cfg: config.Config, key: str, payload: dict, item_ids: tuple[str, ...] = ()) -> jobs.Job:
    with jobs.open_store() as store:
        return jobs.enqueue(store, handler_key=key, payload=payload, cfg=cfg, item_ids=item_ids)


def no_jobs() -> bool:
    with jobs.open_store() as store:
        return jobs.list_jobs(store) == ()


def reports(cfg: config.Config, job_id: str) -> tuple[dict, ...]:
    return intake_cli.ARTIFACTS.committed(cfg, job_id)


def by_title(cfg: config.Config, job_id: str) -> dict[str, dict]:
    return {report["track"]["title"]: report for report in reports(cfg, job_id)}


def codes(envelope: dict) -> list[str]:
    return [w["code"] for w in envelope["warnings"]]


def default_tracklist(cfg: config.Config, stem: str) -> Path:
    """The tracklist's expected path, spelled out here rather than asked of the code."""
    token = hashlib.sha256(b"ID3").hexdigest()[:12]
    return cfg.paths.download_staging / intake_cli.TRACKLISTS_DIR / f"{stem}-{token}.tracklist.txt"


def unwritable_tracklists(monkeypatch):
    """Every tracklist write is refused; anything else is written. Returns the real writer."""
    real = config.atomic_write_bytes

    def failing(payload, path, **kwargs):
        if str(path).endswith(intake_cli.TRACKLIST_SUFFIX):
            raise PermissionError(13, "Permission denied", str(path))
        return real(payload, path, **kwargs)

    monkeypatch.setattr(config, "atomic_write_bytes", failing)
    return real


def unkept_answers(monkeypatch) -> None:
    def failing(self, plan, answers):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(acrcloud.RecognitionCache, "write", failing)


class Track:
    """A provider playlist row in the shape the Tidal reader reads."""

    def __init__(self, track_id: str, artist: str, name: str, *, isrc: str = "") -> None:
        self.id = track_id
        self.name = name
        self.artist = {"name": artist}
        self.isrc = isrc


def bind_playlist(monkeypatch, reference: str, tracks: list[Track]) -> FakeCatalogue:
    fake = FakeCatalogue(playlists={reference: FakePagedPlaylist(tracks)})
    monkeypatch.setattr(catalogue, "resolve", catalogue_factory(fake))
    return fake


def show_tracks(job_id: str) -> list[dict]:
    envelope = ok(drive(["job", "show", job_id]))
    return envelope["data"]["progress"][cli_jobs.TRACKS_FIELD]


def test_the_intake_keys_resolve_to_the_one_worker_and_the_job_verbs_spell_them_alike():
    """``cli.jobs`` spells these rather than importing the feature module, and
    identify adjudicates under its own key and tells doctor it needs the library."""
    for key in (SET_KEY, PLAYLIST_KEY):
        assert handlers.resolve(key) is intake_cli.handle
        assert key not in handlers.HANDLERS_NOT_YET_BOUND
    assert cli_jobs.INTAKE_HANDLERS == intake_cli.INTAKE_KEYS
    assert cli_jobs.INTAKE_TRACKS_KEY == intake_cli.TRACKS
    assert cli_jobs.INTAKE_PLAYLIST_KEY == intake_cli.PLAYLIST_NAME
    assert cli_jobs.INTAKE_SOURCE_KEY == intake_cli.SOURCE
    assert cli_jobs.INTAKE_HEARTS == intake_cli.FAVORITES
    assert registry.entry("intake.identify").adjudicates
    assert "library.mounted" in registry.entry("intake.identify").doctor_checks


# The set: identify at the queue


def test_queueing_a_set_identifies_it_and_gives_the_driver_one_item_per_track(cfg, library, recognised):
    three_tracks(recognised)
    path = recording(library)
    job_id, envelope = queued_set(path)
    assert envelope["data"]["state"] == "queued"
    assert (envelope["data"]["progress"]["calls"], envelope["data"]["progress"]["parts"]) == (3, 1)
    assert len(recognised.requests) == 3
    items = items_of(job_id)
    assert len(items) == 3
    assert all(item.item_id.startswith("rc_") for item in items), "an item is a digest, not a name"
    job = job_of(job_id)
    assert job.payload[intake_cli.SOURCE] == str(path.absolute())
    assert [job.payload[key] for key in (intake_cli.CALLS, intake_cli.UNREACHED, intake_cli.PARTS)] == [3, 0, 1]
    assert codes(envelope) == [intake_cli.TRACKLIST_WRITTEN], "a set that fits one run is one part"
    frozen = job.payload[intake_cli.TRACKS]
    assert {said["title"] for said in frozen.values()} == {"Sun Path", "Tide", "Glass Hour"}
    assert all(said["ref"] == "" for said in frozen.values())
    assert list(frozen) == [item.item_id for item in items], "item order is the set order"
    assert resume_argv(job_id) == ["intake", "set", str(path.absolute()), "--job", job_id]


def test_a_set_nobody_recognised_is_an_honest_zero_that_says_what_it_cost(cfg, library, recognised):
    """And identify, asked again, writes no tracklist and reports three empty arrays."""
    recognised.answers[:] = [miss(), miss(), miss()]
    path = recording(library)
    envelope = ok(drive(["intake", "set", str(path)]))
    assert envelope["outcome"] == str(Outcome.NO_OP)
    assert envelope["data"]["state"] == "nothing-identified"
    assert envelope["data"]["job_id"] == ""
    progress = envelope["data"]["progress"]
    assert (progress["calls"], progress["chunks"]) == (3, 3)
    assert progress["source"] == str(path.absolute())
    assert no_jobs(), "a set with nothing identified must queue nothing"
    recognised.answers[:] = [miss(), miss(), miss()]
    envelope = ok(identify(path, "--refresh"))
    assert envelope["data"] == {"matched": [], "needs_review": [], "missing": []}
    assert not (cfg.paths.download_staging / intake_cli.TRACKLISTS_DIR).exists()
    assert codes(envelope) == []


def test_a_set_where_chunks_got_no_answer_and_the_rest_named_nothing_is_a_failure_not_a_zero(
    cfg, library, recognised
):
    """Absence read as evidence of absence, refused. Two chunks unanswered and
    one miss is not a set nobody recognised."""
    recognised.answers[:] = [ConnectionError("down"), miss(), ConnectionError("down")]
    envelope = refused(fresh(library), ExitCode.UPSTREAM_UNAVAILABLE, "intake-recognition-failed")
    assert envelope["cause"]["detail"]["unreached"] == 2
    assert envelope["cause"]["detail"]["calls"] == 3
    assert no_jobs()


def test_a_set_identified_over_incomplete_coverage_queues_with_a_warning_and_freezes_the_gap(
    cfg, library, recognised
):
    recognised.answers[:] = [hit("Aurora Bloom", "Sun Path", isrc="X1"), ConnectionError("down"), miss()]
    job_id, envelope = queued_set(recording(library))
    assert codes(envelope) == [intake_cli.TRACKLIST_WRITTEN, "recognition-incomplete"]
    assert "1 of 3" in envelope["warnings"][1]["message"]
    assert envelope["data"]["progress"]["unreached"] == 1
    assert job_of(job_id).payload[intake_cli.UNREACHED] == 1
    code, resumed = drive(resume_argv(job_id))
    assert resumed["data"]["progress"]["unreached"] == 1, "the gap was forgotten on resume"
    assert resumed["data"]["progress"]["calls"] == 3


# U103: identification asks the library, writes its tracklist, and is paid once


def tracklist_note(envelope: dict) -> dict:
    notes = [w for w in envelope["warnings"] if w["code"] == intake_cli.TRACKLIST_WRITTEN]
    assert len(notes) == 1, envelope["warnings"]
    return notes[0]


def test_the_tracklist_is_a_list_the_match_verb_reads_back_row_for_row(cfg, library, recognised):
    """The file is a door, not a souvenir: what identify wrote, match reads."""
    from cratekit.acquire import match_cli

    recognised.answers[:] = [hit("Aurora Bloom", "Sun Path (Dub Mix)", isrc="X1"), hit("Nova Reef", "Tide"), miss()]
    out = library / "lists"
    path = recording(library)
    ok(identify(path, "--out", str(out)))
    (written,) = list(out.iterdir())
    rows = match_cli.read_list(written)
    said = [("Aurora Bloom", "Sun Path", "Dub Mix"), ("Nova Reef", "Tide", "")]
    assert [(row.artist, row.title, row.version) for row in rows] == said
    # A set writes its tracklist where --out says: the remedy the folder
    # refusal names is a flag this verb takes.
    elsewhere = library / "set lists"
    envelope = ok(drive(["intake", "set", str(path), "--out", str(elsewhere)]))
    (written,) = list(elsewhere.iterdir())
    assert envelope["data"]["progress"][intake_cli.TRACKLIST] == str(written)
    assert not (cfg.paths.download_staging / intake_cli.TRACKLISTS_DIR).exists()


def test_a_tracklist_folder_that_is_a_file_is_refused_before_any_spend(cfg, library, recognised):
    """Named by --out on identify, or the default under staging on a set."""
    three_tracks(recognised)
    blocker = library / "not-a-folder"
    blocker.write_text("x")
    path = recording(library)
    refused(identify(path, "--out", str(blocker)), ExitCode.PRECONDITION, "intake-list-unusable")
    blocker = cfg.paths.download_staging / intake_cli.TRACKLISTS_DIR
    blocker.parent.mkdir(parents=True, exist_ok=True)
    blocker.write_text("x")
    envelope = refused(drive(["intake", "set", str(path)]), ExitCode.PRECONDITION, "intake-list-unusable")
    assert any("--out" in step for step in envelope["cause"]["remediation"]["steps"])
    assert recognised.requests == [], "the refusal was paid for"
    assert recognised.ledger.used() == 0
    assert no_jobs()


def test_a_tracklist_that_cannot_be_written_refuses_and_says_the_answers_were_kept(
    cfg, library, recognised, monkeypatch
):
    """Over a gap the refusal promises only the gap's price, never a free rerun."""
    recognised.answers[:] = [hit("Aurora Bloom", "Sun Path"), ConnectionError("down"), miss()]
    real = unwritable_tracklists(monkeypatch)
    path = recording(library)
    code, envelope = identify(path)
    message = envelope["cause"]["message"]
    assert "spends nothing" not in message
    assert "pays only for the 1 chunk(s)" in message
    recognised.answers[:] = [hit("Nova Reef", "Tide")]
    code, envelope = identify(path)
    assert code == int(ExitCode.PRECONDITION), envelope
    # The constructor reclassifies a refusal chained from a permission error,
    # and keeps the site's own slug beside it.
    assert envelope["cause"]["reason"] == "path-permission-denied"
    assert envelope["cause"]["detail"]["declared_reason"] == "intake-list-unusable"
    assert "spends nothing" in envelope["cause"]["message"]
    monkeypatch.setattr(config, "atomic_write_bytes", real)
    envelope = ok(identify(path))
    assert len(recognised.requests) == 4, "the promise in the refusal was false"


def test_a_second_identify_over_the_same_recording_makes_zero_transport_calls(cfg, library, recognised):
    """The tracklist is still written, from kept answers."""
    three_tracks(recognised)
    path = recording(library)
    first_code, first = identify(path)
    assert len(recognised.requests) == 3
    second_code, second = identify(path)
    assert (first_code, second_code) == (OK, OK)
    assert len(recognised.requests) == 3, "the second pass reached the transport"
    assert recognised.ledger.used() == 3, "the second pass was counted as spend"
    assert second["data"] == first["data"]
    assert intake_cli.CACHE_SERVED not in codes(first)
    served = [w for w in second["warnings"] if w["code"] == intake_cli.CACHE_SERVED]
    assert len(served) == 1 and "3 of 3" in served[0]["message"]
    assert "--refresh" in served[0]["message"]
    # A changed recording misses the cache and is paid for.
    path.write_bytes(b"ID3 and then a different set entirely")
    recognised.answers[:] = [hit("Other Act", "Other Record"), miss(), miss()]
    envelope = ok(identify(path))
    assert len(recognised.requests) == 6, "a changed file was served the old answers"
    assert [row["title"] for row in envelope["data"]["missing"]] == ["Other Record"]


def test_identify_then_set_pays_for_recognition_once_and_the_job_says_it_cost_nothing(
    cfg, library, recognised
):
    """The ordinary two step use; an identify with nothing to ask a person is an OK exit."""
    three_tracks(recognised)
    owned(library, "Aurora Bloom - Sun Path.flac")
    path = recording(library)
    identified = ok(identify(path))
    assert identified["pending_human_action"] is None
    assert (len(identified["data"]["matched"]), len(identified["data"]["missing"])) == (1, 2)
    job_id, envelope = queued_set(path)
    assert len(recognised.requests) == 3, "intake set paid for the recording again"
    assert recognised.ledger.used() == 3
    assert envelope["data"]["progress"]["calls"] == 0
    frozen = job_of(job_id).payload[intake_cli.TRACKS]
    assert [said["title"] for said in frozen.values()] == ["Sun Path", "Tide", "Glass Hour"]


# R-925: a queued set's tracks can be read, in a file and through job show


def test_set_and_identify_write_the_same_tracklist_naming_every_row_in_order(cfg, library, recognised):
    three_tracks(recognised)
    path = recording(library, "friday night.mp3")
    job_id, envelope = queued_set(path)
    written = default_tracklist(cfg, "friday night")
    from_set = written.read_bytes()
    assert from_set == THREE_TRACKS.encode()
    assert envelope["data"]["progress"][intake_cli.TRACKLIST] == str(written)
    note = tracklist_note(envelope)
    assert str(written) in note["message"] and "3 identified" in note["message"]
    written.unlink()
    identified = ok(identify(path))
    assert written.read_text(encoding="utf-8") == THREE_TRACKS
    assert written.read_bytes() == from_set, "set and identify wrote different tracklists"
    note = tracklist_note(identified)
    assert str(written) in note["message"] and "3 identified" in note["message"]
    assert len(recognised.requests) == 3


def test_a_set_whose_tracklist_cannot_be_written_is_queued_and_says_where_to_read_it(
    cfg, library, recognised, monkeypatch
):
    """The job is what the spend bought; a convenience file does not withhold it."""
    three_tracks(recognised)
    unwritable_tracklists(monkeypatch)
    job_id, envelope = queued_set(recording(library))
    assert len(items_of(job_id)) == 3
    assert envelope["data"]["progress"][intake_cli.TRACKLIST] is None
    assert codes(envelope) == [intake_cli.TRACKLIST_UNWRITTEN]
    note = envelope["warnings"][0]["message"]
    assert f"crate job show {job_id}" in note and "PermissionError" in note
    assert not list(cfg.paths.download_staging.rglob("*" + intake_cli.TRACKLIST_SUFFIX))


def test_job_show_lists_every_track_an_intake_set_froze_in_set_order(cfg, library, recognised):
    recognised.answers[:] = [hit("Aurora Bloom", "Sun Path (Dub Mix)", isrc="X1"), hit("Nova Reef", "Tide")]
    recognised.answers.append(hit("Mira Vale", "Glass Hour", isrc="X3"))
    job_id, _ = queued_set(recording(library))
    items = [item.item_id for item in items_of(job_id)]
    assert show_tracks(job_id) == [
        {"item": items[0], "artist": "Aurora Bloom", "title": "Sun Path", "version": "Dub Mix", "isrc": "X1"},
        {"item": items[1], "artist": "Nova Reef", "title": "Tide", "version": "", "isrc": None},
        {"item": items[2], "artist": "Mira Vale", "title": "Glass Hour", "version": "", "isrc": "X3"},
    ]
    code, text = drive_human(["job", "show", job_id])
    assert code == OK, text
    assert "  tracks: 3\n" in text
    assert "    1. Aurora Bloom - Sun Path (Dub Mix), isrc X1\n" in text
    assert "    2. Nova Reef - Tide, no isrc\n" in text
    assert "    3. Mira Vale - Glass Hour, isrc X3\n" in text


def test_a_job_of_another_handler_lists_no_tracks_and_is_not_driven_under_this_envelope(cfg, library):
    """The payload carries a ``tracks`` key on purpose, so only the handler
    gate stands between it and the listing."""
    payload = {"source": "x", "tracks": {"x": {"artist": "Aurora Bloom", "title": "Sun Path"}}}
    job = enqueue(cfg, "master", payload, ("x",))
    envelope = ok(drive(["job", "show", job.job_id]))
    assert cli_jobs.TRACKS_FIELD not in envelope["data"]["progress"]
    code, text = drive_human(["job", "show", job.job_id])
    assert "tracks:" not in text and "Sun Path" not in text
    code, envelope = drive(["intake", "set", "x", "--job", job.job_id])
    assert envelope["cause"]["reason"] == "job-unknown", envelope
    assert "not an intake job" in envelope["cause"]["message"]
    assert states(job.job_id) == {"x": jobs.ItemState.PENDING}


def test_identify_reports_the_coverage_rule_and_a_gap_is_paid_for_again_and_nothing_else_is(
    cfg, library, recognised
):
    """A chunk that got no answer is never kept, so the second pass fills it."""
    recognised.answers[:] = [hit("Aurora Bloom", "Sun Path", isrc="X1"), ConnectionError("down"), miss()]
    path = recording(library)
    first = ok(identify(path))
    assert codes(first) == [intake_cli.TRACKLIST_WRITTEN, "recognition-incomplete"]
    assert [row["title"] for row in first["data"]["missing"]] == ["Sun Path"]
    recognised.answers[:] = [hit("Nova Reef", "Tide", isrc="X2")]
    second = ok(identify(path))
    assert len(recognised.requests) == 4
    assert recognised.requests[-1].sample == b"chunk@25", "the wrong chunk was paid for"
    assert "recognition-incomplete" not in codes(second)
    assert [row["title"] for row in second["data"]["missing"]] == ["Sun Path", "Tide"]


def test_answers_that_could_not_be_kept_are_said_on_both_verbs(cfg, library, recognised, monkeypatch):
    three_tracks(recognised)
    unkept_answers(monkeypatch)
    path = recording(library)
    envelope = ok(identify(path))
    assert intake_cli.CACHE_UNWRITTEN in codes(envelope)
    three_tracks(recognised)
    _, queued = queued_set(path)
    assert intake_cli.CACHE_UNWRITTEN in codes(queued)
    recognised.answers[:] = [miss(), miss(), miss()]
    code, envelope = drive(["intake", "set", str(path)])
    assert envelope["data"]["state"] == "nothing-identified"
    assert codes(envelope) == [intake_cli.CACHE_UNWRITTEN], "an empty set hid its unkept answers"


def test_refresh_pays_for_every_chunk_again_and_the_new_answers_replace_the_kept_ones(
    cfg, library, recognised
):
    """A kept miss is served until somebody asks again. This is the asking."""
    recognised.answers[:] = [hit("Aurora Bloom", "Sun Path", isrc="X1"), miss(), miss()]
    path = recording(library)
    identify(path)
    recognised.answers[:] = [hit("Aurora Bloom", "Sun Path", isrc="X1"), hit("Nova Reef", "Tide", isrc="X2"), miss()]
    refreshed = ok(identify(path, "--refresh"))
    assert len(recognised.requests) == 6, "--refresh read the kept answers"
    assert [row["title"] for row in refreshed["data"]["missing"]] == ["Sun Path", "Tide"]
    assert intake_cli.CACHE_SERVED not in codes(refreshed)
    job_id, queued = queued_set(path)
    assert len(recognised.requests) == 6, "the refreshed answers were not kept"
    assert len(items_of(job_id)) == 2
    recognised.answers[:] = [miss(), miss(), miss()]
    code, again = drive(["intake", "set", str(path), "--refresh"])
    assert len(recognised.requests) == 9, "intake set --refresh read the kept answers"
    assert again["data"]["state"] == "nothing-identified"


def test_two_recordings_sharing_a_stem_keep_a_tracklist_each(cfg, library, recognised):
    """A recorder names every set the same. The name carries the audio's digest."""
    first, second = library / "aug" / "REC001.WAV", library / "sep" / "REC001.WAV"
    for path, audio in ((first, b"august"), (second, b"september")):
        path.parent.mkdir()
        path.write_bytes(audio)
    three_tracks(recognised)
    identify(first)
    recognised.answers[:] = [hit("Other Act", "Other Record"), miss(), miss()]
    identify(second)
    folder = cfg.paths.download_staging / intake_cli.TRACKLISTS_DIR
    texts = sorted(path.read_text() for path in folder.iterdir())
    assert texts == [THREE_TRACKS, "Other Act - Other Record\n"]


def test_a_recording_with_no_digest_is_named_by_its_path_so_two_folders_still_differ(tmp_path):
    def name(path: Path, digest: str = "") -> str:
        return intake_cli.tracklist_name(intake_cli.SetRecording.local(path), digest)

    one, other = name(tmp_path / "a" / "REC001.WAV"), name(tmp_path / "b" / "REC001.WAV")
    assert one != other
    assert one.startswith("REC001-") and one.endswith(intake_cli.TRACKLIST_SUFFIX)
    assert name(tmp_path / "REC001.WAV", "ab" * 32) == "REC001-abababababab.tracklist.txt"


def test_an_absent_library_is_refused_before_the_spend_and_never_read_as_an_empty_one(
    cfg, library, recognised, tmp_path
):
    """Absence read as evidence of absence, refused: an unplugged drive would
    otherwise report every owned track missing with a clean exit."""
    three_tracks(recognised)
    path = tmp_path / "set.mp3"
    path.write_bytes(b"ID3")
    (library / "Music").rmdir()
    refused(identify(path), ExitCode.LIBRARY_UNAVAILABLE, "library-volume-unmounted")
    assert recognised.requests == [], "the refusal was paid for"


def test_a_repeated_recording_in_one_set_is_one_item_per_play_and_one_per_fold(cfg, library, recognised):
    recognised.answers[:] = [hit("Aurora Bloom", "Sun Path", isrc="X1")] * 2 + [hit("Nova Reef", "Tide", isrc="X2")]
    job_id, _ = queued_set(recording(library))
    assert len(items_of(job_id)) == 2


def test_the_help_text_and_the_registry_summary_say_what_the_verb_takes():
    """SEAM P6, both ways: since U104 these two verbs take a mix URL, so the
    help and the summary say so. The URL's behaviour is ``test_set_fetch.py``."""
    import argparse

    for name, build in (("intake.set", intake_cli.build_set), ("intake.identify", intake_cli.build_identify)):
        parser = argparse.ArgumentParser()
        build(parser, None)
        source = next(a for a in parser._actions if a.dest == "source")
        assert all(words in source.help for words in ("on this machine", "mix URL", "yt-dlp"))
        entry = next(e for e in registry.ENTRIES if e.name == name)
        assert "mix URL" in entry.summary
        checks = entry.doctor_checks
        assert "binary.ffprobe" in checks and "credential.recognition" in checks
        # U129. intake.set plans the account playlist; identify does not.
        assert ("credential.provider" in checks) is (name == "intake.set")
        if name == "intake.set":
            assert any(g.name == "intake.set.account.confirm" for g in entry.gates)
            assert "remote" in entry.writes
        # Only an address needs the downloader, so doctor does not demand it.
        assert "binary.yt-dlp" not in checks


def test_a_missing_recording_is_refused_by_name_and_a_tilde_is_expanded_before_the_look(
    cfg, library, recognised, monkeypatch
):
    missing = drive(["intake", "set", str(library / "no-such-set.mp3")])
    refused(missing, ExitCode.PRECONDITION, "intake-list-unusable")
    assert recognised.requests == []
    three_tracks(recognised)
    monkeypatch.setenv("HOME", str(library))
    recording(library, "friday.mp3")
    job_id, _ = queued_set(Path("~/friday.mp3"))
    assert job_of(job_id).payload[intake_cli.SOURCE] == str(library / "friday.mp3")


def test_the_gate_refuses_a_set_with_no_credentials_and_touches_no_seam(cfg, library, monkeypatch):
    monkeypatch.setattr(recognize.binaries, "find", lambda name: f"/usr/bin/{name}")
    transport = FakeTransport()
    monkeypatch.setattr(acrcloud, "http_transport", transport)
    refused(fresh(library), ExitCode.PRECONDITION, "intake-recognition-unready")
    assert transport.requests == []
    assert no_jobs()


def test_a_spend_refusal_at_the_queue_is_reported_as_policy_and_queues_nothing(cfg, library, recognised):
    recognised.answers[:] = [hit("Aurora Bloom", "Sun Path"), {"status": {"code": 3003, "msg": "limit"}}]
    envelope = refused(fresh(library), ExitCode.REFUSED_BY_POLICY, "intake-recognition-spend-bound")
    assert envelope["cause"]["detail"]["kind"] == "provider-quota"
    assert no_jobs()


# The worker, through the real resume path


def test_identify_and_a_set_job_report_owned_offered_and_missing(cfg, library, recognised):
    """Read from the store, not the exit code. R-422: identify asks the library too."""
    three_tracks(recognised)
    held = owned(library, "Aurora Bloom - Sun Path.flac")
    owned(library, "Nova Reef - Tide (Someone Remix).flac")
    path = recording(library)
    code, envelope = identify(path)
    assert code == int(ExitCode.PENDING_HUMAN), envelope
    assert envelope["outcome"] == str(Outcome.PENDING)
    data = envelope["data"]
    assert [row["title"] for row in data["matched"]] == ["Sun Path"]
    assert data["matched"][0]["paths"] == [str(held)]
    assert [row["title"] for row in data["needs_review"]] == ["Tide"]
    assert [row["title"] for row in data["missing"]] == ["Glass Hour"]
    with review.open_store(cfg) as items:
        page = review.list_items(items, handler_key="intake.identify")
    assert [item.item_id for item in page.items] == [data["needs_review"][0]["review_item"]]
    assert envelope["pending_human_action"]["kind"] == "review"
    job_id, queued = queued_set(path)
    written = Path(queued["data"]["progress"][intake_cli.TRACKLIST])
    written.unlink()
    envelope = ok(drive(resume_argv(job_id)))
    assert not written.exists(), "a resumed set wrote its tracklist again"
    assert intake_cli.TRACKLIST_WRITTEN not in codes(envelope)
    assert envelope["data"]["state"] == "succeeded"
    assert set(states(job_id).values()) == {jobs.ItemState.DONE}
    assert job_of(job_id).state is jobs.JobState.SUCCEEDED
    found = by_title(cfg, job_id)
    assert found["Sun Path"]["state"] == "owned"
    assert found["Sun Path"]["paths"] == [str(held)]
    assert found["Tide"]["state"] == "offered"
    assert found["Tide"]["review_item"]
    assert found["Glass Hour"]["state"] == "missing"
    assert found["Glass Hour"]["acquisitions"], "a missing track carries its acquisition options"
    assert all(report["acquired"] is False for report in found.values())
    progress = envelope["data"]["progress"]
    assert progress["reported"] == 3
    assert (progress["owned"], progress["offered"], progress["missing"]) == (1, 1, 1)
    assert progress["acquired"] == 0
    assert progress["by_reason"] == {
        "owned": {"exact": 1}, "offered": {"version-differs": 1}, "missing": {"not-in-library": 1}, "suppressed": {}
    }
    for item in items_of(job_id):
        assert item.artifact and Path(item.artifact).is_file()
        assert json.loads(Path(item.artifact).read_text())["item_id"] == item.item_id
    # The worker reads each item's own track and never the first.
    assert [r["track"]["title"] for r in reports(cfg, job_id)] == ["Sun Path", "Tide", "Glass Hour"]
    assert [r["item_id"] for r in reports(cfg, job_id)] == [i.item_id for i in items_of(job_id)]
    # A stray file beside the reports does not take the summary down.
    first = Path(items_of(job_id)[0].artifact)
    (first.parent / "notes.json").write_text("{}")
    (first.parent / "0001 (copy).json").write_text("{}")
    envelope = ok(drive(resume_argv(job_id)))
    assert envelope["data"]["progress"]["reported"] == 3


def test_an_offered_track_is_a_review_item_asked_once_however_often_it_is_redone(cfg, library, recognised):
    """R-140, one layer down: an offer is a question, not an acquisition."""
    recognised.answers[:] = [hit("Nova Reef", "Tide", isrc="X2"), miss(), miss()]
    owned(library, "Nova Reef - Tide (Someone Remix).flac")
    job_id, _ = queued_set(recording(library))
    drive(resume_argv(job_id))
    report = by_title(cfg, job_id)["Tide"]
    with review.open_store(cfg) as items:
        page = review.list_items(items, queue=str(review.Queue.VERSION_MATCH))
    assert [item.item_id for item in page.items] == [report["review_item"]]
    assert page.items[0].verdict is None
    assert not list(library.rglob("*_inboxed.xml")), "an offer wrote an intake file"
    assert not list(library.rglob("*_synced.xml"))
    job = job_of(job_id)
    offered = next(item for item in items_of(job_id) if job.payload[intake_cli.TRACKS][item.item_id]["title"] == "Tide")
    # What a resume does to an item a killed driver had claimed: the worker
    # runs it again, whole. The offer underneath is content addressed.
    first = intake_cli.handle(job, offered, cfg)
    second = intake_cli.handle(job, offered, cfg)
    assert first.final == second.final
    with review.open_store(cfg) as items:
        page = review.list_items(items, queue=str(review.Queue.VERSION_MATCH))
    assert len(page.items) == 1


def test_a_failure_mid_set_fails_that_item_leaves_the_job_resumable_and_the_resume_redoes_only_it(
    cfg, library, recognised, monkeypatch
):
    """The item's cause is asserted, not the exit code."""
    job_id, _ = queued_three(recognised, library)
    real = intake_cli.resolve_track
    resolved: list[str] = []

    def failing(wanted, job, frozen):
        resolved.append(wanted.title)
        if wanted.title == "Tide":
            raise refuse(
                "unavailable-transient",
                "the review store could not be opened mid set",
                remedy=Remedy.RETRY_LATER,
                retryable=True,
                origin=("test",),
            )
        return real(wanted, job, frozen)

    monkeypatch.setattr(intake_cli, "resolve_track", failing)
    code, envelope = drive(resume_argv(job_id))
    # A JOB THAT ENDED BADLY IS NOT AN OK EXIT: the verb re-raises the cause,
    # and the envelope carries the partial failure with the item's own cause.
    assert code != OK, envelope
    assert envelope["cause"]["reason"] == "unavailable-transient"
    assert envelope["cause"]["detail"]["failed"] == 1
    tide = next(item for item in items_of(job_id) if item.state is jobs.ItemState.FAILED)
    assert job_of(job_id).payload[intake_cli.TRACKS][tide.item_id]["title"] == "Tide"
    assert tide.cause.reason == "unavailable-transient"
    assert "mid set" in tide.cause.message
    assert sorted(map(str, states(job_id).values())) == sorted(map(str, [jobs.ItemState.DONE] * 2 + [jobs.ItemState.FAILED]))
    assert job_of(job_id).state is jobs.JobState.FAILED
    assert len(reports(cfg, job_id)) == 2
    monkeypatch.setattr(
        intake_cli, "resolve_track", lambda w, j, c: (resolved.append(w.title), real(w, j, c))[1]
    )
    with jobs.open_store() as store:
        jobs.retry(store, job_id)
    before = len(resolved)
    envelope = ok(drive(resume_argv(job_id)))
    assert set(states(job_id).values()) == {jobs.ItemState.DONE}
    assert resolved[before:] == ["Tide"], "the resume redid more than the failed item"
    assert len(reports(cfg, job_id)) == 3


def test_the_frozen_library_reaches_the_worker_not_the_live_one(
    cfg, library, recognised, tmp_path, monkeypatch
):
    """KTD9. The divergence must come from the file, since a still set root variable
    relocates both readings (docs/solutions/workflow-issues/
    a-frozen-config-is-frozen-against-the-file-not-against-an-env-override.md)."""
    three_tracks(recognised)
    owned(library, "Aurora Bloom - Sun Path.flac")
    job_id, _ = queued_set(recording(library))
    elsewhere = tmp_path / "elsewhere"
    (elsewhere / "Music").mkdir(parents=True)
    (elsewhere / "db").mkdir()
    (elsewhere / "Music" / "Nova Reef - Tide.flac").write_bytes(b"")
    monkeypatch.delenv(config.ENV_LIBRARY_ROOT)
    _configure(elsewhere)
    assert config.load().library.root == elsewhere, (
        "the live configuration still names the queued library, so the two "
        "readings cannot differ and this test would pass either way"
    )
    envelope = ok(drive(resume_argv(job_id)))
    assert "config-drift" in codes(envelope), envelope
    found = by_title(cfg, job_id)
    assert found["Sun Path"]["state"] == "owned", "the live library was consulted"
    assert found["Tide"]["state"] == "missing", "the live library was consulted"


def test_the_library_is_indexed_once_per_drive_not_once_per_item(cfg, library, recognised, monkeypatch):
    job_id, _ = queued_three(recognised, library)
    walks: list[Path] = []
    real = match.index_library

    def counting(root, **kwargs):
        walks.append(root)
        return real(root, **kwargs)

    monkeypatch.setattr(match, "index_library", counting)
    intake_cli.reset_cache()
    drive(resume_argv(job_id))
    assert walks == [library / "Music"]


def test_an_open_job_with_no_items_refuses_rather_than_reporting_success(cfg, library):
    """A job queued by a build before this unit. The zero item rule."""
    job = enqueue(cfg, SET_KEY, {intake_cli.SOURCE: str(library / "old.mp3")})
    code, envelope = drive(["intake", "set", str(library / "old.mp3"), "--job", job.job_id])
    assert envelope["cause"]["reason"] == "internal-error", envelope
    assert "did not record what its items were" in envelope["cause"]["message"]
    assert job_of(job.job_id).state is jobs.JobState.QUEUED


def test_an_item_the_payload_does_not_carry_fails_by_name_rather_than_resolving_nothing(cfg, library):
    job = enqueue(cfg, SET_KEY, {intake_cli.SOURCE: "x", intake_cli.TRACKS: {}}, ("rc_orphan",))
    with pytest.raises(CratekitError) as excinfo:
        intake_cli.handle(job, items_of(job.job_id)[0], cfg)
    assert excinfo.value.cause.reason == "internal-error"
    assert excinfo.value.cause.detail["item_id"] == "rc_orphan"


def test_an_intake_job_that_owns_a_row_by_isrc_retires_the_question_an_earlier_job_asked(
    cfg, library, tmp_path
):
    """THE PATH THAT FILED THE LIVE ITEMS: the stale version questions were
    asked by intake jobs, and a later intake job owned their rows by ISRC, so
    the per item worker must retire a question as well as ask one."""
    owned(library, "04A - 126 - Malive - Burning (Radio Edit).flac")
    said = {"id": "301", "artist": {"name": "Malive"}, "title": "Burning (Extended Mix)", "isrc": "USNRS2644532"}
    line = match.read_row(said, origin=match.TIDAL, position=1)
    earlier = enqueue(cfg, PLAYLIST_KEY, {intake_cli.SOURCE: "x"})
    later = enqueue(cfg, PLAYLIST_KEY, {intake_cli.SOURCE: "y"})
    asked = intake_cli.resolve_track(line, earlier, cfg)
    assert (asked.state, asked.why) == (match.MatchState.NEEDS_REVIEW, match.Why.VERSION_DIFFERS)
    with review.open_store(cfg) as items:
        assert [one.item_id for one in review.list_items(items)] == [asked.item_id]
    tagged_container(
        tmp_path,
        library / "Music" / "04A - 126 - Malive, Tito Azevedo, MRQZ - Burning (Extended Mix).flac",
        artist="Malive, Tito Azevedo, MRQZ",
        title="04A - 126 - Burning (Extended Mix)",
        isrc="USNRS2644532",
    )
    intake_cli.reset_cache()
    settled = intake_cli.resolve_track(line, later, cfg)
    assert (settled.state, settled.why) == (match.MatchState.MATCHED, match.Why.ISRC_EXACT)
    with review.open_store(cfg) as items:
        assert [one.item_id for one in review.list_items(items)] == []
        retired = review.get(items, asked.item_id)
    assert retired.verdict is review.Verdict.SUPERSEDED
    assert retired.actor == "isrc-exact"


# The playlist: list at the queue


def test_queueing_a_playlist_lists_it_through_the_catalogue_and_keys_items_by_provider_id(
    cfg, library, monkeypatch
):
    sun = Track("101", "Aurora Bloom", "Sun Path", isrc="X1")
    fake = bind_playlist(monkeypatch, "pl-1", [sun, Track("102", "Nova Reef", "Tide", isrc="X2"), sun])
    envelope = ok(drive(["intake", "playlist", "pl-1"]))
    job_id = envelope["data"]["job_id"]
    assert fake.playlists_asked_for == ["pl-1"]
    assert [item.item_id for item in items_of(job_id)] == ["101", "102"]
    frozen = job_of(job_id).payload[intake_cli.TRACKS]
    assert frozen["102"] == {
        "artist": "Nova Reef", "title": "Tide", "version": "", "key": None, "isrc": "X2", "origin": match.TIDAL,
        "ref": "102", "spelled": "Tide", "other_reading": None, "several_artists": False,
    }
    assert resume_argv(job_id) == ["intake", "playlist", "pl-1", "--job", job_id]
    assert [(row["item"], row["title"], row["isrc"]) for row in show_tracks(job_id)] == [
        ("101", "Sun Path", "X1"),
        ("102", "Tide", "X2"),
    ]


def test_a_playlist_job_runs_pending_to_done_through_the_resume_path(cfg, library, monkeypatch):
    bind_playlist(monkeypatch, "pl-1", [Track("101", "Aurora Bloom", "Sun Path"), Track("102", "Nova Reef", "Tide")])
    owned(library, "Aurora Bloom - Sun Path.flac")
    code, envelope = drive(["intake", "playlist", "pl-1"])
    job_id = envelope["data"]["job_id"]
    assert [row["isrc"] for row in show_tracks(job_id)] == [None, None]
    envelope = ok(drive(resume_argv(job_id)))
    assert envelope["data"]["state"] == "succeeded"
    assert states(job_id) == {"101": jobs.ItemState.DONE, "102": jobs.ItemState.DONE}
    found = by_title(cfg, job_id)
    assert found["Sun Path"]["state"] == "owned"
    assert found["Tide"]["state"] == "missing"
    assert envelope["data"]["progress"]["acquired"] == 0


def test_job_alone_continues_a_playlist_from_its_frozen_source_and_a_different_one_refuses(
    cfg, library, monkeypatch
):
    """U1170: --job without the URL reads the job's source; a URL that differs is
    refused by name before anything is driven, and the same URL still drives."""
    fake = bind_playlist(
        monkeypatch, "pl-1", [Track("101", "Aurora Bloom", "Sun Path"), Track("102", "Nova Reef", "Tide")]
    )
    owned(library, "Aurora Bloom - Sun Path.flac")
    job_id = ok(drive(["intake", "playlist", "pl-1"]))["data"]["job_id"]
    code, refused = drive(["intake", "playlist", "pl-other", "--job", job_id])
    assert code == int(ExitCode.PRECONDITION), refused
    assert refused["cause"]["reason"] == "intake-list-unusable"
    assert "pl-1" in refused["cause"]["message"] and "pl-other" in refused["cause"]["message"]
    assert states(job_id) == {"101": jobs.ItemState.PENDING, "102": jobs.ItemState.PENDING}
    assert job_of(job_id).state is jobs.JobState.QUEUED
    envelope = ok(drive(["intake", "playlist", "--job", job_id]))
    assert envelope["data"]["state"] == "succeeded"
    assert states(job_id) == {"101": jobs.ItemState.DONE, "102": jobs.ItemState.DONE}
    assert ok(drive(["intake", "playlist", " pl-1 ", "--job", job_id]))["data"]["state"] == "succeeded"
    assert fake.playlists_asked_for == ["pl-1"]


def test_a_job_frozen_as_a_bare_id_continues_by_its_url_or_share_link(cfg, library, monkeypatch):
    """A sync pass freezes the bare identifier; the person types the URL (U1170 review)."""
    pid = "0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"
    other = "1a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"
    bind_playlist(monkeypatch, pid, [Track("101", "Aurora Bloom", "Sun Path")])
    with jobs.open_store() as store:
        job = intake_cli.queue_playlist(
            store, cfg, handler_key="intake.playlist", reference=pid,
            tracks={"101": {"artist": "Aurora Bloom", "title": "Sun Path", "ref": "101"}},
        )
    url = f"https://tidal.com/playlist/{pid.upper()}"
    code, refused = drive(["intake", "playlist", f"https://tidal.com/playlist/{other}", "--job", job.job_id])
    assert code == int(ExitCode.PRECONDITION), refused
    for typed in (url, f"{url}?u", f"https://listen.tidal.com/playlist/{pid}"):
        assert ok(drive(["intake", "playlist", typed, "--job", job.job_id]))["data"]["state"] == "succeeded"


def test_favorites_continues_by_any_spelling_of_its_frozen_source(cfg, library, monkeypatch):
    bind_hearts(monkeypatch, [Track("201", "Aurora Bloom", "Sun Path")])
    job_id = ok(drive(["intake", "playlist", "favorites"]))["data"]["job_id"]
    assert ok(drive(["intake", "playlist", "Favorites", "--job", job_id]))["data"]["state"] == "succeeded"
    code, refused = drive(["intake", "playlist", "pl-1", "--job", job_id])
    assert code == int(ExitCode.PRECONDITION), refused
    assert "favorites" in refused["cause"]["message"]


@pytest.mark.parametrize("typed", [["pl-1"], []], ids=["named", "job-alone"])
def test_a_set_job_is_refused_by_name_and_nothing_of_it_is_driven(cfg, monkeypatch, typed):
    """R-2857: the shared worker would drive it, over a source nobody compared."""
    bind_playlist(monkeypatch, "pl-1", [Track("101", "Aurora Bloom", "Sun Path")])
    job = enqueue(
        cfg, SET_KEY, {"source": "a set.mp3", "tracks": {"1": {"artist": "A", "title": "B"}}}, ("1",)
    )
    code, refused = drive(["intake", "playlist", *typed, "--job", job.job_id])
    assert code == int(ExitCode.PRECONDITION), refused
    assert refused["cause"]["reason"] == "job-unknown"
    assert "was queued by crate intake set" in refused["cause"]["message"]
    (step,) = refused["cause"]["remediation"]["steps"]
    assert step.endswith(f"crate intake set 'a set.mp3' --job {job.job_id}")
    assert states(job.job_id) == {"1": jobs.ItemState.PENDING}
    assert job_of(job.job_id).state is jobs.JobState.QUEUED


@pytest.mark.parametrize("argv", [[], [""], ["  "]], ids=["none", "empty", "blank"])
def test_a_new_playlist_job_with_no_source_refuses_and_queues_nothing(cfg, argv):
    code, refused = drive(["intake", "playlist", *argv])
    assert code == int(ExitCode.PRECONDITION), refused
    assert refused["cause"]["reason"] == "intake-list-unusable"
    assert no_jobs()


def test_no_provider_session_and_a_playlist_the_catalogue_cannot_list_refuse_and_queue_nothing(
    cfg, monkeypatch
):
    """No session refuses honestly; an unlistable playlist is unreadable, not empty."""
    assert catalogue.bound() is True
    code, envelope = drive(["intake", "playlist", "pl-1"])
    assert code != OK
    assert envelope["cause"]["reason"] == "credential-missing"
    assert no_jobs()
    bind_playlist(monkeypatch, "pl-1", [])
    code, envelope = drive(["intake", "playlist", "pl-other"])
    assert envelope["cause"]["reason"] == "label-playlist-unreadable", envelope
    assert no_jobs()


@pytest.mark.parametrize("reference", ["pl-1", "favorites"], ids=["playlist", "account-with-no-hearts"])
def test_an_empty_listing_queues_nothing_and_says_so(cfg, monkeypatch, reference):
    if reference == "favorites":
        bind_hearts(monkeypatch, [])
    else:
        bind_playlist(monkeypatch, "pl-1", [])
    envelope = ok(drive(["intake", "playlist", reference]))
    assert envelope["outcome"] == str(Outcome.NO_OP)
    assert envelope["data"]["state"] == "no-tracks"
    assert envelope["data"]["job_id"] == ""
    assert envelope["data"]["progress"]["source"] == reference
    code, text = drive_human(["intake", "playlist", reference])
    assert code == OK, text
    assert text.splitlines()[0] == "intake.playlist: no_op", text
    assert "  job:" not in text, text
    assert "drive it with" not in text, text


@pytest.mark.parametrize(
    "tracks, said, positions",
    [
        ([Track("101", "Aurora Bloom", "Sun Path"), Track("", "Nova Reef", "Tide")], "", [2]),
        ([Track("101", "", "Sun Path")], "names no artist", None),
        # U213. Where the playlist is all the verb was asked, the refusal is the answer.
        ([Track("101", "Aurora Bloom", "Sun Path"), Track("102", "Nova Reef", "")], "track 2 names no title", None),
    ],
    ids=["no-identifier-by-position", "no-artist", "no-title"],
)
def test_a_row_the_reader_refuses_refuses_the_playlist_and_queues_nothing(
    cfg, monkeypatch, tracks, said, positions
):
    bind_playlist(monkeypatch, "pl-1", tracks)
    code, envelope = drive(["intake", "playlist", "pl-1"])
    assert envelope["cause"]["reason"] == "intake-list-unusable", envelope
    assert said in envelope["cause"]["message"]
    if positions is not None:
        assert envelope["cause"]["detail"]["positions"] == positions
    assert no_jobs()


def test_a_row_titled_wholly_in_brackets_is_queued_under_its_words(cfg, library, monkeypatch):
    """U213. ``[Premade Sandwiches]`` read as no title and refused the playlist."""
    rows = [Track("101", "Aurora Bloom", "Sun Path"), Track("105", "Glass Animals", "[Premade Sandwiches]")]
    bind_playlist(monkeypatch, "pl-1", rows)
    queued = ok(drive(["intake", "playlist", "pl-1"]))
    assert [(row["item"], row["title"]) for row in show_tracks(queued["data"]["job_id"])] == [
        ("101", "Sun Path"),
        ("105", "Premade Sandwiches"),
    ]


def _readable(tracks, *, declared=None):
    fake = FakeCatalogue(playlists={"pl-1": FakePagedPlaylist(tracks, declared=declared)})
    return intake_cli.list_playlist_readable(fake, "pl-1")


def test_the_readable_listing_of_a_clean_playlist_is_the_declared_one():
    tracks = [Track("101", "Aurora Bloom", "Sun Path", isrc="X1"), Track("102", "Nova Reef", "Tide")]
    fake = FakeCatalogue(playlists={"pl-1": FakePagedPlaylist(tracks, declared=3)})
    declared, short = intake_cli.list_playlist_declared(fake, "pl-1")
    listing = _readable(tracks, declared=3)
    assert listing.tracks == declared
    assert listing.short == short and short is not None
    assert listing.unread == {}
    assert listing.order == ("101", "102")


def test_the_readable_listing_sets_aside_a_refused_row_by_id_in_its_place():
    listing = _readable(
        [
            Track("101", "Aurora Bloom", "Sun Path"),
            Track("102", "Nova Reef", "", isrc="X2"),
            Track("103", "", "Glass Hour"),
            Track("101", "Aurora Bloom", "Sun Path"),
            Track("102", "Nova Reef", ""),
        ]
    )
    assert list(listing.tracks) == ["101"]
    assert listing.order == ("101", "102", "103")
    assert listing.unread == {
        "102": intake_cli.Unreadable(
            ref="102", artist="Nova Reef", title="", isrc="X2",
            why="the account lists it with no title",
        ),
        "103": intake_cli.Unreadable(
            ref="103", artist="", title="Glass Hour", isrc="",
            why="the account lists it with no artist",
        ),
    }
    assert listing.unread["102"].said() == {"artist": "Nova Reef", "title": "", "isrc": "X2"}
    # A track one row of which reads is read and not set aside.
    listing = _readable([Track("102", "Nova Reef", ""), Track("102", "Nova Reef", "Tide")])
    assert listing.tracks["102"]["title"] == "Tide"
    assert listing.unread == {}
    assert listing.order == ("102",)
    # A row carrying no id is still refused by position.
    with pytest.raises(CratekitError) as refused:
        _readable([Track("101", "Aurora Bloom", "Sun Path"), Track("", "Nova Reef", ""), Track("", "", "X")])
    assert refused.value.cause.reason == "intake-list-unusable"
    assert refused.value.cause.detail["positions"] == [2, 3]


def test_a_set_aside_track_names_the_half_the_reader_names():
    """The gate's word and the single playlist verb's word are one word."""
    listing = _readable([Track("104", "", "()"), Track("105", "Nova Reef", "[]")])
    assert {ref: one.why for ref, one in listing.unread.items()} == {
        "104": "the account lists it with no title",
        "105": "the account lists it with no title",
    }
    for track in (Track("104", "", "()"), Track("105", "Nova Reef", "[]")):
        with pytest.raises(match.UnreadableList, match="names no title"):
            match.read_row(track, origin=match.TIDAL, position=1)


# U70: the reserved reference ``favorites`` lists the account's hearts


def bind_hearts(monkeypatch, hearts: list[Track]) -> StrictCatalogue:
    """The account's hearts on a catalogue that refuses anything undeclared."""
    fake = StrictCatalogue(hearts=hearts)
    monkeypatch.setattr(catalogue, "resolve", catalogue_factory(fake))
    return fake


def five_hearts() -> list[Track]:
    return [
        Track("201", "Aurora Bloom", "Sun Path"),
        Track("202", "Nova Reef", "Tide"),
        Track("203", "Mira Vale", "Glass Hour"),
        Track("204", "Lumen Drift", "Salt Road"),
        Track("205", "Kite Harbor", "Low Tide Signal"),
    ]


def hearts_library(library, monkeypatch) -> StrictCatalogue:
    """Five hearts: two owned, one held in another version, two missing."""
    fake = bind_hearts(monkeypatch, five_hearts())
    for name in ("Aurora Bloom - Sun Path", "Mira Vale - Glass Hour", "Nova Reef - Tide (Someone Remix)"):
        owned(library, f"{name}.flac")
    return fake


def queued_hearts(cfg, library, monkeypatch, spelled: str = "favorites") -> tuple[str, StrictCatalogue]:
    fake = hearts_library(library, monkeypatch)
    envelope = ok(drive(["intake", "playlist", spelled]))
    return envelope["data"]["job_id"], fake


def test_favorites_lists_the_hearts_resolves_each_and_rereads_the_reasons_on_every_resume(
    cfg, library, monkeypatch
):
    """Missing hearts carry the provider id ``intake missing --job`` asks for, and reasons
    come from the committed artifacts. Every human case is a tripwire on the json."""
    from cratekit import cli
    from cratekit.cli import render

    def tripwire(*args, **kwargs):
        raise AssertionError("json mode reached a human renderer")

    for owner, name in ((cli, "_drive_argv"), (render, "render_job_state"), (render, "render_import_proof")):
        monkeypatch.setattr(owner, name, tripwire)
    job_id, fake = queued_hearts(cfg, library, monkeypatch)
    assert fake.heart_listings == 1
    assert fake.playlists_asked_for == [], "the reserved reference reached playlist_for"
    assert [item.item_id for item in items_of(job_id)] == ["201", "202", "203", "204", "205"]
    job = job_of(job_id)
    assert job.handler_key == PLAYLIST_KEY
    assert job.payload[intake_cli.SOURCE] == "favorites"
    assert job.payload["source_id"] == "favorites"
    assert resume_argv(job_id) == ["intake", "playlist", "favorites", "--job", job_id]
    envelope = ok(drive(resume_argv(job_id)))
    assert set(envelope["data"]) == {"job_id", "state", "cause", "progress"}
    assert envelope["data"]["state"] == "succeeded"
    progress = envelope["data"]["progress"]
    assert (progress["owned"], progress["offered"], progress["missing"]) == (2, 1, 2)
    assert progress["acquired"] == 0
    found = by_title(cfg, job_id)
    assert {title for title, report in found.items() if report["state"] == "owned"} == {"Sun Path", "Glass Hour"}
    assert found["Tide"]["state"] == "offered"
    missing = [report for report in reports(cfg, job_id) if report["state"] == "missing"]
    assert sorted(report["track"]["ref"] for report in missing) == ["204", "205"]
    assert all(report["item_id"] == report["track"]["ref"] for report in missing)
    again = ok(drive(resume_argv(job_id)))
    reasons = again["data"]["progress"]["by_reason"]
    assert reasons == progress["by_reason"]
    assert reasons == {
        "owned": {"exact": 2}, "offered": {"version-differs": 1}, "missing": {"not-in-library": 2}, "suppressed": {}
    }
    owned(library, "Lumen Drift - Salt Road.flac")
    code, envelope = drive(["intake", "playlist", "favorites"])
    second = envelope["data"]["job_id"]
    drive(resume_argv(second))
    assert second != job_id
    assert by_title(cfg, second)["Salt Road"]["state"] == "owned"
    assert by_title(cfg, second)["Low Tide Signal"]["state"] == "missing"


@pytest.mark.parametrize("spelled", ["Favorites", " FAVORITES "])
def test_the_reserved_reference_is_read_however_it_is_cased(cfg, library, monkeypatch, spelled):
    job_id, fake = queued_hearts(cfg, library, monkeypatch, spelled)
    assert fake.playlists_asked_for == []
    assert job_of(job_id).payload[intake_cli.SOURCE] == "favorites"


class Truncated(StrictCatalogue):
    def favourite_tracks(self):
        raise listing.ListingTruncated("favorite_tracks spent its whole budget")


class Expired(StrictCatalogue):
    def favourite_tracks(self):
        raise refuse(
            "credential-missing",
            "the stored session expired mid listing",
            remedy=Remedy.REAUTHENTICATE_PROVIDER,
            origin=("test",),
        )


def _no_id_third() -> StrictCatalogue:
    hearts = five_hearts()
    hearts[2] = Track("", "Mira Vale", "Glass Hour")
    return StrictCatalogue(hearts=hearts)


@pytest.mark.parametrize(
    "fake, reason, detail",
    [
        (lambda: Truncated(hearts=five_hearts()), "label-playlist-unreadable", {"kind": "ListingTruncated"}),
        (UnreadableCatalogue, "label-playlist-unreadable", {}),
        (Expired, "credential-missing", {}),
        (_no_id_third, "intake-list-unusable", {"positions": [3]}),
    ],
    ids=["truncated-refuses-whole", "unreadable-not-empty", "adapter-refusal-passes-through", "no-id-by-position"],
)
def test_a_hearts_listing_that_fails_refuses_and_queues_nothing(cfg, monkeypatch, fake, reason, detail):
    monkeypatch.setattr(catalogue, "resolve", catalogue_factory(fake()))
    code, envelope = drive(["intake", "playlist", "favorites"])
    assert code != OK
    assert envelope["cause"]["reason"] == reason, envelope
    assert {key: envelope["cause"]["detail"][key] for key in detail} == detail
    assert no_jobs()


def test_a_playlist_reference_still_reaches_the_playlist_and_not_the_hearts(cfg, monkeypatch):
    fake = StrictCatalogue(
        playlists={"pl-1": FakePagedPlaylist([Track("101", "Aurora Bloom", "Sun Path")])},
        hearts=five_hearts(),
    )
    monkeypatch.setattr(catalogue, "resolve", catalogue_factory(fake))
    envelope = ok(drive(["intake", "playlist", "pl-1"]))
    assert fake.heart_listings == 0
    assert "source_id" not in job_of(envelope["data"]["job_id"]).payload


def test_the_strict_catalogue_answers_the_hearts_and_declares_exactly_the_seams_protocol():
    strict = StrictCatalogue(hearts=five_hearts())
    assert "favourite_tracks" in PROTOCOL_METHODS
    assert [track.id for track in strict.favourite_tracks()] == ["201", "202", "203", "204", "205"]
    with pytest.raises(AssertionError):
        strict.add_heart
    declared = {name for name, one in vars(catalogue.Catalogue).items() if callable(one) and not name.startswith("_")}
    assert declared == PROTOCOL_METHODS


# The item key


def test_a_recognised_track_is_keyed_by_recording_version_and_isrc_and_a_provider_row_by_its_id():
    plain = match.Wanted(artist="Aurora Bloom", title="Sun Path")
    same = match.Wanted(artist="aurora bloom", title="SUN PATH")
    remix = match.Wanted(artist="Aurora Bloom", title="Sun Path", version="Someone Remix")
    coded = match.Wanted(artist="Aurora Bloom", title="Sun Path", isrc="X1")
    provider = match.Wanted(artist="Aurora Bloom", title="Sun Path", origin=match.TIDAL, ref="101")
    assert intake_cli.item_key(plain) == intake_cli.item_key(same)
    assert intake_cli.item_key(plain) != intake_cli.item_key(remix)
    assert intake_cli.item_key(plain) != intake_cli.item_key(coded)
    assert intake_cli.item_key(provider) == "101"
    assert intake_cli.item_key(plain).startswith("rc_")
    assert "Sun" not in intake_cli.item_key(plain), "an item identifier is never a display name"
    # Two emoji titles fold to one recording token but the key hashes the
    # identity, so they are two items; a title that folds keeps its key.
    fire = match.Wanted(artist="Aurora Bloom", title="\U0001f525")
    drop = match.Wanted(artist="Aurora Bloom", title="\U0001f4a7")
    assert intake_cli.item_key(fire) != intake_cli.item_key(drop)
    token = match.recording_token("Aurora Bloom", "Sun Path")
    assert intake_cli.item_key(plain) == "rc_" + match.digest(token, "", "")


def test_a_frozen_row_thaws_to_the_row_the_engine_reads():
    said = dict(artist="Aurora Bloom", title="Sun Path", version="Someone Remix", key="8A", isrc="X1")
    row = match.Wanted(**said, origin=match.TEXT, spelled="Sun Path (Someone Remix)")
    thawed = intake_cli.thawed(next(iter(intake_cli.frozen_rows((row,)).values())))
    assert {name: getattr(thawed, name) for name in said} == said
    assert thawed.recording == row.recording
    assert thawed.listed == row.listed
    assert thawed.identity == row.identity


def test_a_titles_other_reading_survives_the_freeze():
    """``resolve_one`` asks the library about the second reading of an
    ambiguous title, so a freeze that dropped it would narrow the question."""
    row = match.read_text_lines("Aurora Bloom - Sun Path - Live\n")[0]
    assert row.other_reading is not None, "the fixture title is not ambiguous"
    said = next(iter(intake_cli.frozen_rows((row,)).values()))
    assert said["other_reading"] == list(row.other_reading)
    thawed = intake_cli.thawed(said)
    assert thawed.other_reading == row.other_reading
    assert [(r.title, r.version) for r in thawed.readings] == [(r.title, r.version) for r in row.readings]
    plain = intake_cli.thawed({"artist": "A", "title": "T", "other_reading": ["only-one"]})
    assert plain.other_reading is None, "a malformed reading is dropped, not guessed"


# R-301: the recognition section is what the paid path reads


@pytest.mark.parametrize("verb", ["identify", "set"])
def test_an_unconfigured_machine_meets_a_monthly_bound_before_the_first_call(cfg, library, recognised, verb):
    """THE COST R-301 NAMED: with nothing configured the per run cap was the only bound."""
    recognised.ledger.record(config.DEFAULT_RECOGNITION_MONTHLY_CALLS - 1)
    three_tracks(recognised)
    envelope = refused(fresh(library, verb), ExitCode.REFUSED_BY_POLICY, "intake-recognition-spend-bound")
    detail = envelope["cause"]["detail"]
    assert detail["kind"] == "monthly"
    assert detail["bound"] == config.DEFAULT_RECOGNITION_MONTHLY_CALLS
    assert detail["key"] == "recognition.monthly_calls"
    assert "recognition.monthly_calls" in envelope["cause"]["message"]
    assert recognised.requests == [], "the month's bound was paid past"
    assert recognised.ledger.used() == config.DEFAULT_RECOGNITION_MONTHLY_CALLS - 1


@pytest.mark.parametrize("verb", ["identify", "set"])
def test_the_configured_host_and_month_are_the_ones_every_paid_call_meets(library, recognised, verb):
    """A month within the bound is paid for, and a queued set freezes the section."""
    _recognition(library, monthly_calls=2)
    three_tracks(recognised)
    code, envelope = fresh(library, verb)
    assert code == int(ExitCode.REFUSED_BY_POLICY), envelope
    assert envelope["cause"]["detail"]["bound"] == 2
    assert recognised.requests == []
    assert no_jobs(), "a refused set queued a job"
    _recognition(library, host="identify-eu-west-1.acrcloud.com", monthly_calls=3)
    three_tracks(recognised)
    code, envelope = drive(["intake", verb, str(recording(library))])
    assert code in OK_OR_ASKED, envelope
    assert [request.url for request in recognised.requests] == [
        f"https://identify-eu-west-1.acrcloud.com{acrcloud.ENDPOINT}"
    ] * 3
    assert recognised.ledger.used() == 3
    if verb == "set":
        frozen = jobs.frozen_config(job_of(envelope["data"]["job_id"])).recognition
        assert frozen == config.RecognitionConfig(host="identify-eu-west-1.acrcloud.com", monthly_calls=3)


# R-678: what a person reads without asking for json


def test_queueing_and_resolving_favorites_name_the_job_each_count_its_reasons_and_the_next_command(
    cfg, library, monkeypatch
):
    """The sittings read the identifier from ``job list --output json`` every time (R-678, R-682)."""
    hearts_library(library, monkeypatch)
    code, text = drive_human(["intake", "playlist", "favorites"])
    assert code == OK, text
    with jobs.open_store() as store:
        (job,) = jobs.list_jobs(store)
    job_id, lines = job.job_id, text.splitlines()
    assert f"  job: {job_id}, queued" in lines, text
    assert f"  drive it with: crate intake playlist favorites --job {job_id}" in lines, text
    assert "  items: 0 of 5 settled" in lines, text
    code, text = drive_human(resume_argv(job_id))
    assert code == OK, text
    lines = text.splitlines()
    assert f"  job: {job_id}, succeeded" in lines, text
    owned_at = lines.index("  owned: 2 already in the library")
    assert lines[owned_at + 1] == "    by reason: exact 2", text
    offered_at = lines.index(OFFERED_LINE)
    assert lines[offered_at + 1] == "    by reason: version-differs 1", text
    missing_at = lines.index("  missing: 2 not in the library")
    assert lines[missing_at + 1] == "    by reason: not-in-library 2", text
    suppressed_at = lines.index("  suppressed: 0 deleted on purpose")
    assert lines[suppressed_at + 1] == f"  next: crate intake missing --job {job_id}", text
    assert sum(line.startswith("    by reason:") for line in lines) == 3, text
    assert not any(line.startswith("  drive it with:") for line in lines), text


def test_a_report_without_a_reason_counts_in_its_state_and_under_no_reason(cfg, monkeypatch):
    """Reports no worker writes today: a state word the counts do not know is counted nowhere."""
    reports = [{"state": "owned", "why": why} for why in ("exact", "isrc-exact", "", 3)]
    reports += [{"state": "owned"}, {"state": "misplaced", "why": "exact"}]
    monkeypatch.setattr(intake_cli.jobs.Artifacts, "committed", lambda *args: reports)

    class Job:
        job_id = "j-1"
        payload: dict = {}

    summary = intake_cli._summary(cfg, Job())

    assert summary["owned"] == 5
    assert summary["reported"] == 6
    assert summary["by_reason"] == {"owned": {"exact": 1, "isrc-exact": 1}, "offered": {}, "missing": {}, "suppressed": {}}


def test_a_resolution_with_nothing_missing_names_no_next_command(cfg, library, monkeypatch):
    bind_playlist(monkeypatch, "pl-1", [Track("101", "Aurora Bloom", "Sun Path")])
    owned(library, "Aurora Bloom - Sun Path.flac")
    code, envelope = drive(["intake", "playlist", "pl-1"])
    code, text = drive_human(resume_argv(envelope["data"]["job_id"]))
    assert code == OK, text
    lines = text.splitlines()
    assert "  owned: 1 already in the library" in lines, text
    assert "  missing: 0 not in the library" in lines, text
    assert not any(line.startswith("  next:") for line in lines), text


# R-706: a set longer than one run is identified in parts and lands as one


def test_a_set_longer_than_one_run_is_queued_as_one_job_with_the_parts_said(
    cfg, library, recognised, monkeypatch
):
    """Three chunks under a run bound of two is two parts, the spend's split and not the set's."""
    monkeypatch.setattr(acrcloud, "MAX_CALLS_PER_RUN", 2)
    three_tracks(recognised)
    path = recording(library)
    job_id, envelope = queued_set(path)
    assert envelope["data"]["progress"]["parts"] == 2
    assert envelope["data"]["progress"]["calls"] == 3
    assert len(recognised.requests) == 3
    assert codes(envelope) == [intake_cli.TRACKLIST_WRITTEN, intake_cli.IN_PARTS]
    note = envelope["warnings"][1]["message"]
    assert "2 even parts" in note and "3 chunk(s)" in note and "one batch" in note
    with jobs.open_store() as store:
        assert len(jobs.list_jobs(store)) == 1, "a split set queued more than one job"
    job = job_of(job_id)
    assert job.payload[intake_cli.PARTS] == 2
    frozen = job.payload[intake_cli.TRACKS]
    assert [said["title"] for said in frozen.values()] == ["Sun Path", "Tide", "Glass Hour"]
    assert [item.item_id for item in items_of(job_id)] == list(frozen), "item order is the set order"
    code, resumed = drive(resume_argv(job_id))
    assert resumed["data"]["progress"]["parts"] == 2, "the split was forgotten on resume"
    # Identify says the same parts note, of a list.
    three_tracks(recognised)
    code, envelope = identify(path, "--refresh")
    assert code in OK_OR_ASKED, envelope
    assert codes(envelope) == [intake_cli.TRACKLIST_WRITTEN, intake_cli.IN_PARTS]
    note = envelope["warnings"][1]["message"]
    assert "one list" in note and "batch" not in note, "identify lands nothing"
    assert [row["title"] for row in envelope["data"]["missing"]] == ["Sun Path", "Tide", "Glass Hour"]


def test_a_recording_over_the_parts_ceiling_is_refused_at_the_queue_and_queues_nothing(
    cfg, library, recognised, monkeypatch
):
    """Four chunks under a run bound of one is four parts, one over the ceiling of three."""
    monkeypatch.setattr(acrcloud, "MAX_CALLS_PER_RUN", 1)
    monkeypatch.setattr(acrcloud, "FfmpegCarver", lambda: FakeCarver(100.0))
    three_tracks(recognised)
    envelope = refused(fresh(library), ExitCode.REFUSED_BY_POLICY, "intake-recognition-spend-bound")
    detail = envelope["cause"]["detail"]
    assert [detail[key] for key in ("kind", "parts", "ceiling", "planned")] == ["per-run", acrcloud.MAX_PARTS, 3, 4]
    assert recognised.requests == []
    assert no_jobs()


# U120: the date a heart was made rides on the job's frozen row


def test_a_hearts_job_freezes_when_each_heart_was_made_and_a_playlist_job_does_not(cfg, library, monkeypatch):
    """The month a landed heart goes to is read from the job, never from the
    account again (U113's rule), so the listing records the account's date."""
    from datetime import datetime, timedelta, timezone

    hearts = five_hearts()
    hearts[0].user_date_added = datetime(2026, 10, 1, 3, 0, tzinfo=timezone.utc)
    # An older client spells it ``date_added``; a local moment is kept as UTC.
    hearts[1].date_added = datetime(2026, 9, 30, 22, 0, tzinfo=timezone(timedelta(hours=-5)))
    hearts[2].user_date_added = "not a date"
    bind_hearts(monkeypatch, hearts)
    owned(library, "Aurora Bloom - Sun Path.flac")
    envelope = ok(drive(["intake", "playlist", "favorites"]))
    job_id = envelope["data"]["job_id"]
    frozen = job_of(job_id).payload[intake_cli.TRACKS]
    assert frozen["201"][intake_cli.HEARTED] == "2026-10-01T03:00:00+00:00"
    assert frozen["202"][intake_cli.HEARTED] == "2026-10-01T03:00:00+00:00"
    # THE KEY IS ON EVERY ROW, None for a heart the account dates nowhere, so
    # a row with no key at all is one an older build froze.
    assert frozen["203"][intake_cli.HEARTED] is None
    assert frozen["204"][intake_cli.HEARTED] is None
    # The worker thaws the row as before and its report carries the date along.
    drive(resume_argv(job_id))
    found = by_title(cfg, job_id)
    assert found["Sun Path"]["track"][intake_cli.HEARTED] == "2026-10-01T03:00:00+00:00"
    assert found["Salt Road"]["track"][intake_cli.HEARTED] is None
    assert intake_cli.thawed(frozen["201"]).ref == "201"
    rows = [Track("301", "Someone", "Something")]
    rows[0].user_date_added = datetime(2026, 10, 1, tzinfo=timezone.utc)
    bind_playlist(monkeypatch, "pl-1", rows)
    envelope = ok(drive(["intake", "playlist", "pl-1"]))
    frozen = job_of(envelope["data"]["job_id"]).payload[intake_cli.TRACKS]
    assert intake_cli.HEARTED not in frozen["301"]


def test_a_playlist_served_stale_refuses_and_queues_nothing(cfg, monkeypatch):
    """R-2939. The eight it served were queued, and the rest said to be withheld."""
    tracks = [Track(str(100 + one), f"Artist {one}", f"Title {one}") for one in range(58)]
    fake = FakeCatalogue(playlists={"pl-1": StalePlaylist(tracks)})
    monkeypatch.setattr(catalogue, "resolve", catalogue_factory(fake))
    code, refused = drive(["intake", "playlist", "pl-1"])
    assert code == int(ExitCode.UPSTREAM_UNAVAILABLE), refused
    cause = refused["cause"]
    assert cause["detail"]["problem"] == "read-stale"
    assert "then run crate intake playlist pl-1 again" in cause["message"]
    assert "run crate intake playlist pl-1 again" in " ".join(cause["remediation"]["steps"])
    assert "withh" not in str(refused)
    assert no_jobs()
