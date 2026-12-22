"""A pass that downloads one recording from two releases keeps one copy (U1198).

All is real but the account, the adapter, the tail's first steps and the
landing: the pass, its jobs, ``name apply``, the decoder and the files, which
are small generated FLACs. The stand ins are :mod:`tests.test_sync_land`'s.
"""

# ruff: noqa: F811, the fixtures below are imported from the sync land suite by name
from __future__ import annotations

import dataclasses
import os
import shutil
from pathlib import Path

import pytest

from cratekit.acquire import match
from cratekit.analysis import decode
from cratekit.cli import fork, sync_land, sync_night
from cratekit.cli import tail as tail_chain
from cratekit.core import binaries, config, jobs, tags
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import account_playlists, landing, one_recording
from cratekit.write import naming_cli
from tests._containers import ffmpeg
from tests._sync_builders import exited
from tests.acquire_fakes import FakeSource, Landing
from tests.cli_drive import drive
from tests.intake.test_workers import Track
from tests.test_sync_all import _playlist, bind_playlists
from tests.test_sync_land import (  # noqa: F401 - fixtures by name
    _by_key,
    _land_runs,
    _refused,
    _staged,
    _summary,
    machine,
    tail,
)

ARTIST, TITLE = "Aurora Bloom", "Sun Path"
NAMED = f"{ARTIST} - {TITLE}.flac"
ISRC = "GBAAA2601101"

#: The bytes of each generated file, by tone and compression, made once a process.
_MADE: dict[tuple[int, int], bytes] = {}


def _flac(folder: Path, tone: int, level: int) -> bytes:
    """One second of ``tone`` hertz: equal samples for one tone, other bytes at each level."""
    if (tone, level) not in _MADE:
        out = folder / f"made-{tone}-{level}.flac"
        ffmpeg("-f", "lavfi", "-i", f"sine=frequency={tone}:duration=1",
               "-compression_level", str(level), str(out))
        _MADE[tone, level] = out.read_bytes()
        out.unlink()
    return _MADE[tone, level]


@dataclasses.dataclass(frozen=True)
class Release:
    """One release of a recording as the provider lists it and as it downloads."""

    ref: str
    date: str = ""
    isrc: str = ""
    tone: int = 440
    level: int = 5
    title: str = TITLE
    artist: str = ARTIST
    #: The title the file is tagged with, the listed one unless said.
    tagged: str = ""
    broken: bool = False

    def track(self) -> Track:
        return Track(self.ref, self.artist, self.title, isrc=self.isrc)

    def write(self, path: Path) -> None:
        data = bytearray(_flac(path.parent, self.tone, self.level))
        if self.broken:
            middle = len(data) // 2
            data[middle : middle + 2000] = bytes(2000)
        path.write_bytes(bytes(data))
        said = {"artist": ARTIST, "title": self.tagged or self.title}
        said |= {"date": self.date} if self.date else {}
        said |= {"isrc": self.isrc} if self.isrc else {}
        assert tags.write_tags(path, said)


#: The single, with no ISRC, and the later compilation carrying one.
SINGLE = Release("9001", date="2013-04-01")
COMPILATION = Release("1002", date="2016-09-30", isrc=ISRC, level=0)


@pytest.fixture
def account(machine, monkeypatch, tail):
    """``list(name=releases, ...)`` puts playlists on the account; the real ``name apply`` runs."""
    cfg, script = machine
    monkeypatch.setattr(naming_cli, "_recorded", lambda _cfg: ())
    known: dict[str, Release] = {}

    def fetch(self, request, destination: Path) -> Path:
        script.fetched.append(request)
        destination.mkdir(parents=True, exist_ok=True)
        path = destination / f"{request.key}.flac"
        known[request.key].write(path)
        return path

    def dispatch(argv):
        if "name" in argv and "apply" in argv:
            tail.calls.append(list(argv))
            tail.named.append(list(argv))
            return tail.real(argv)
        return tail(argv)

    monkeypatch.setattr(FakeSource, "fetch", fetch)
    monkeypatch.setattr(tail_chain, "dispatch", dispatch)

    def lists(**playlists: tuple[Release, ...]) -> None:
        for release in (one for held in playlists.values() for one in held):
            known[release.ref] = release
            script.landings.setdefault(release.ref, Landing())
        bind_playlists(monkeypatch, *(
            (_playlist(f"pl-{name}", name), [one.track() for one in held])
            for name, held in playlists.items()
        ))

    return lists


def _names(folder: Path) -> list[str]:
    return sorted(path.name for path in folder.glob("*.flac"))


def _aside(cfg: config.Config, envelope: dict) -> Path:
    staging = _staged(cfg)
    return staging.with_name(f"{staging.name}-duplicates") / _summary(envelope)["land_name"]


def _to_the_gate(*argv: str) -> dict:
    envelope = exited(drive(["sync", "land", *argv]), ExitCode.PENDING_HUMAN)
    assert _summary(envelope)["stopped_at"] == sync_land.LAND_GATE
    return envelope


def _stopped_as_today(cfg: config.Config, tail, *left: str) -> dict:
    """The pass stopped at the name step on the naming verb's own refusal, nothing moved."""
    envelope = exited(drive(["sync", "land"]), ExitCode.PRECONDITION)
    cause = envelope["cause"]
    assert cause["reason"] == "rename-incomplete", cause
    assert _summary(envelope)["stopped_at"] == sync_land.NAME
    assert sorted(item["from"] for item in cause["detail"]["incomplete"]) == sorted(left)
    assert _names(_staged(cfg)) == sorted(left)
    assert not _aside(cfg, envelope).exists()
    assert one_recording.SET_ASIDE_KEY not in _summary(envelope)
    assert len(tail.named) == 1
    assert not any(argv[:2] == ["intake", "land"] for argv in tail.calls)
    return envelope


def _row(envelope: dict, key: str) -> str:
    data = envelope.get("data") or {}
    if not data.get("checks"):
        data = envelope["cause"]["detail"]["sync_land"]
    (found,) = [row for row in data["checks"] if row["key"] == f"sync.land.{key}"]
    return found["detail"]


def _held(cfg: config.Config, envelope: dict) -> dict[str, list[str]]:
    """What each account playlist's INBOX playlist would hold of the landing, in order."""
    split = account_playlists.split(
        cfg, _summary(envelope)["land_name"], landing.listing(_staged(cfg))
    )
    return {one.source.name: [path.name for path in one.files] for one in split}


def test_two_releases_of_equal_audio_keep_the_earliest_and_reach_the_landing_gate(
    machine, account, tail
):
    """The lower id is the later release, so the date and not the id decides."""
    cfg, _script = machine
    account(Warmup=(COMPILATION, SINGLE))
    envelope = _to_the_gate()

    assert _names(_staged(cfg)) == [NAMED]
    aside = _aside(cfg, envelope)
    assert _names(aside) == ["1002.flac"]
    assert tags.read_tag(aside / "1002.flac", "isrc") == ISRC
    assert tags.read_tag(_staged(cfg) / NAMED, "date") == "2013-04-01"
    (settled,) = _summary(envelope)[one_recording.SET_ASIDE_KEY]
    assert settled == {
        "kept": {"file": "9001.flac", "id": "9001", "released": "2013-04-01"},
        "aside": [{"file": "1002.flac", "id": "1002", "released": "2016-09-30",
                   "moved_to": str(aside / "1002.flac")}],
    }
    said = _row(envelope, "one-recording")
    assert "kept 9001.flac (id 9001, released 2013-04-01)" in said
    assert f"1002.flac (id 1002, released 2016-09-30) is now {aside / '1002.flac'}" in said
    assert not [w for w in envelope["warnings"] if w["code"] == sync_land.UNRECORDED_WARNING]


def test_three_releases_keep_one_and_set_two_aside(machine, account, tail):
    cfg, _script = machine
    third = Release("77", date="2020", level=8)
    account(Warmup=(COMPILATION, third, SINGLE))
    envelope = _to_the_gate()
    assert _names(_staged(cfg)) == [NAMED]
    assert _names(_aside(cfg, envelope)) == ["1002.flac", "77.flac"]


@pytest.mark.parametrize(
    "one, other, kept",
    [
        (Release("9001", date="2013-04-01"), Release("1002", date="2013-04-01"), "1002"),
        (Release("900"), Release("1002"), "900"),
        (Release("9001", date="2019"), Release("1002"), "9001"),
        (Release("9001", date="2013"), Release("1002", date="2013-04-01"), "9001"),
        (Release("9001", date="2013-04-01T00:00:00Z"), Release("1002", date="2013-04-01"), "1002"),
    ],
    ids=["one-date-lower-id", "ids-as-numbers", "undated-last", "a-year-first", "the-day-alone"],
)
def test_the_kept_copy_is_the_earliest_release_then_the_lower_id(
    machine, account, tail, one, other, kept
):
    account(Warmup=(one, other))
    (settled,) = _summary(_to_the_gate())[one_recording.SET_ASIDE_KEY]
    assert settled["kept"]["id"] == kept


def test_equal_names_over_different_audio_stop_as_today(machine, account, tail):
    cfg, _script = machine
    account(Warmup=(SINGLE, dataclasses.replace(COMPILATION, tone=660)))
    envelope = _stopped_as_today(cfg, tail, "1002.flac", "9001.flac")
    assert "their decoded audio differs" in _row(envelope, "left-in-place")


def test_two_equal_and_one_different_under_one_name_stop_with_none_moved(machine, account, tail):
    cfg, _script = machine
    account(Warmup=(SINGLE, COMPILATION, Release("5", date="2021", tone=660)))
    _stopped_as_today(cfg, tail, "1002.flac", "5.flac", "9001.flac")


@pytest.mark.parametrize("both", [False, True], ids=["one-broken", "both-broken-alike"])
def test_a_file_that_will_not_decode_stops_as_today(machine, account, tail, both):
    """Two files broken alike decode to nothing alike, which is no proof of anything."""
    cfg, _script = machine
    other = dataclasses.replace(COMPILATION, broken=True, level=SINGLE.level)
    account(Warmup=(dataclasses.replace(SINGLE, broken=both), other))
    envelope = _stopped_as_today(cfg, tail, "1002.flac", "9001.flac")
    assert "could not be decoded" in _row(envelope, "left-in-place")


def test_no_decoder_on_the_machine_stops_as_today(machine, account, tail, monkeypatch):
    cfg, _script = machine
    account(Warmup=(SINGLE, COMPILATION))
    monkeypatch.setattr(binaries, "find", lambda _name: None)
    envelope = _stopped_as_today(cfg, tail, "1002.flac", "9001.flac")
    assert "could not be decoded" in _row(envelope, "left-in-place")


def test_a_playlist_listing_both_holds_the_kept_one_once_in_its_first_place(
    machine, account, tail
):
    cfg, _script = machine
    before = Release("300", date="2001", title="Tide", tone=500)
    after = Release("400", date="2002", title="Glass Hour", tone=550)
    account(Warmup=(before, COMPILATION, after, SINGLE))
    envelope = _to_the_gate()
    assert _held(cfg, envelope) == {
        "Warmup": [f"{ARTIST} - Tide.flac", NAMED, f"{ARTIST} - Glass Hour.flac"]
    }


def test_two_playlists_listing_one_each_both_hold_the_kept_one(machine, account, tail):
    cfg, _script = machine
    account(Warmup=(SINGLE,), Peak=(COMPILATION,))
    envelope = _to_the_gate()
    assert _held(cfg, envelope) == {"Warmup": [NAMED], "Peak": [NAMED]}


def test_the_pass_continued_after_the_move_downloads_nothing_and_lands_the_kept_one(
    machine, account, tail
):
    cfg, script = machine
    account(Warmup=(SINGLE, COMPILATION))
    first = _to_the_gate()
    script.fetched.clear()

    again = _to_the_gate("--pass-run", _summary(first)["pass_run"])

    assert script.fetched == []
    assert len(_by_key("acquire.download")) == 1
    assert _names(_staged(cfg)) == [NAMED]
    assert _names(_aside(cfg, first)) == ["1002.flac"]
    assert _held(cfg, again) == {"Warmup": [NAMED]}


def test_a_later_pass_asked_for_the_copy_set_aside_finds_the_kept_one_owned(
    machine, account, tail
):
    """The kept file landed, a new playlist lists the other release alone."""
    cfg, script = machine
    account(Warmup=(SINGLE, COMPILATION))
    _to_the_gate()
    shutil.move(_staged(cfg) / NAMED, Path(cfg.library.root) / "Music" / NAMED)
    script.fetched.clear()

    account(Peak=(COMPILATION,))
    code, envelope = drive(["sync", "land"])

    assert (code, envelope["outcome"]) == (int(ExitCode.OK), "no_op"), envelope
    assert script.fetched == []
    assert len(_by_key("acquire.download")) == 1


def test_a_file_the_pass_did_not_download_is_never_moved(machine, account, tail, monkeypatch):
    """One already holding the name, put there while the tail ran, equal audio and all."""
    cfg, _script = machine
    account(Warmup=(SINGLE,))
    stray = _staged(cfg) / NAMED

    def arrive(_job, _item) -> None:
        dataclasses.replace(COMPILATION, date="1999").write(stray)

    tail.work[sync_land.RESTAMP] = arrive
    envelope = exited(drive(["sync", "land"]), ExitCode.PRECONDITION)
    assert envelope["cause"]["reason"] == "rename-incomplete"
    assert _names(_staged(cfg)) == sorted(["9001.flac", NAMED])
    assert not _aside(cfg, envelope).exists()
    assert f"{NAMED} is not a download of this pass" in _row(envelope, "left-in-place")


@pytest.mark.parametrize("which", ["1002.flac", "9001.flac"])
def test_a_file_the_collection_references_is_never_moved(
    machine, account, tail, monkeypatch, which
):
    """Imported between the naming verb's read and the pass's own."""
    cfg, _script = machine
    account(Warmup=(SINGLE, COMPILATION))
    reads = iter([()])
    imported = (str(_staged(cfg) / which),)
    monkeypatch.setattr(naming_cli, "_recorded", lambda _cfg: next(reads, imported))
    envelope = _stopped_as_today(cfg, tail, "1002.flac", "9001.flac")
    assert f"the rekordbox collection references {which}" in _row(envelope, "left-in-place")


def test_a_collection_that_cannot_be_read_moves_nothing(machine, account, tail, monkeypatch):
    cfg, _script = machine
    account(Warmup=(SINGLE, COMPILATION))
    reads = iter([()])

    def recorded(_cfg):
        for first in reads:
            return first
        raise refuse("collection-unreadable", "the collection could not be read", origin=("test",))

    monkeypatch.setattr(naming_cli, "_recorded", recorded)
    envelope = _stopped_as_today(cfg, tail, "1002.flac", "9001.flac")
    assert "the collection could not be read" in _row(envelope, "left-in-place")


def test_a_kept_file_that_would_not_answer_every_row_moves_nothing(machine, account, tail):
    """The account lists the later release under another title than its file carries,
    so the single's file is not that row's, and moving the other would lose it."""
    cfg, _script = machine
    other = dataclasses.replace(COMPILATION, title="Night Ferry", tagged=TITLE)
    account(Warmup=(SINGLE, other))
    envelope = _stopped_as_today(cfg, tail, "1002.flac", "9001.flac")
    assert "alone would not answer Aurora Bloom - Night Ferry" in _row(envelope, "left-in-place")


def test_a_copy_already_set_aside_under_the_name_is_never_replaced(machine, account, tail):
    cfg, _script = machine
    account(Warmup=(SINGLE, COMPILATION))
    first = _to_the_gate()
    aside = _aside(cfg, first) / "1002.flac"
    aside.write_bytes(b"an earlier copy")
    COMPILATION.write(_staged(cfg) / "1002.flac")
    (_staged(cfg) / NAMED).rename(_staged(cfg) / "9001.flac")
    tail.named.clear()

    again = exited(
        drive(["sync", "land", "--pass-run", _summary(first)["pass_run"]]), ExitCode.PRECONDITION
    )

    assert again["cause"]["reason"] == "rename-incomplete"
    assert aside.read_bytes() == b"an earlier copy"
    assert _names(_staged(cfg)) == ["1002.flac", "9001.flac"]
    assert f"{aside} is already there" in _row(again, "left-in-place")


def test_a_folder_inside_the_music_folder_is_never_set_aside_in(machine, account, tail):
    """Staging kept inside the music folder: a copy beside it would read as owned."""
    cfg, script = machine
    paths = dataclasses.replace(
        cfg.paths, download_staging=Path(cfg.library.root) / "Music" / "Downloads"
    )
    inside = dataclasses.replace(cfg, paths=paths)
    with pytest.raises(one_recording._Unsettled, match="inside the music folder"):
        one_recording._folder(inside, "a-pass")
    assert not one_recording.aside_folder(inside, "a-pass").exists()


def test_a_move_the_filesystem_refuses_leaves_the_file_and_no_claim(
    machine, account, tail, monkeypatch
):
    cfg, _script = machine
    third = Release("77", date="2020", level=8)
    account(Warmup=(SINGLE, COMPILATION, third))
    real = os.rename

    def rename(source, target, *args, **kwargs):
        if Path(source).name == "77.flac":
            raise OSError(5, "Input/output error")
        return real(source, target, *args, **kwargs)

    monkeypatch.setattr(one_recording.os, "rename", rename)
    envelope = exited(drive(["sync", "land"]), ExitCode.PRECONDITION)

    assert envelope["cause"]["reason"] == "rename-incomplete"
    assert _names(_staged(cfg)) == ["77.flac", "9001.flac"]
    assert _names(_aside(cfg, envelope)) == ["1002.flac"]
    (settled,) = _summary(envelope)[one_recording.SET_ASIDE_KEY]
    assert [one["id"] for one in settled["aside"]] == ["1002"]
    assert "Input/output error" in _row(envelope, "left-in-place")
    # What the tail left is still kept as the pass's own, the count less the copy moved.
    warned = envelope["cause"]["detail"]["sync_land"].get("warnings", [])
    assert not [w for w in warned if w["code"] == sync_land.UNRECORDED_WARNING]


def test_an_arrival_during_the_tail_is_still_caught_beside_a_copy_set_aside(
    machine, account, tail
):
    """The count is lowered by what was set aside and by nothing more."""
    cfg, _script = machine
    account(Warmup=(SINGLE, COMPILATION))
    stray = Release("600", title="Glass Hour", tone=700)
    tail.work[sync_land.RESTAMP] = lambda _job, _item: stray.write(_staged(cfg) / "600.flac")
    envelope = exited(drive(["sync", "land"]), ExitCode.REFUSED_BY_POLICY)
    assert _summary(envelope)["stopped_at"] == sync_land.LAND
    detail = envelope["cause"]["detail"]
    assert (detail["before"], detail["after"]) == (1, 2)


def test_two_groups_are_settled_each_on_its_own(machine, account, tail):
    """The group that is one recording is settled, and the refusal names the other alone."""
    cfg, _script = machine
    account(Warmup=(
        SINGLE, COMPILATION,
        Release("51", title="Tide", tone=500), Release("52", title="Tide", tone=510),
    ))
    envelope = exited(drive(["sync", "land"]), ExitCode.PRECONDITION)
    cause = envelope["cause"]
    assert sorted(one["from"] for one in cause["detail"]["incomplete"]) == ["51.flac", "52.flac"]
    assert _names(_staged(cfg)) == ["51.flac", "52.flac", NAMED]
    assert _names(_aside(cfg, envelope)) == ["1002.flac"]


def test_name_apply_run_by_hand_over_the_same_files_settles_nothing(machine, account, tail):
    cfg, _script = machine
    staging = _staged(cfg)
    staging.mkdir(parents=True, exist_ok=True)
    for release in (SINGLE, COMPILATION):
        release.write(staging / f"{release.ref}.flac")
    code, envelope = drive(
        ["-d", "name.apply.confirm=apply", "name", "apply", "--root", str(staging)]
    )
    assert envelope["cause"]["reason"] == "rename-incomplete"
    assert _names(staging) == ["1002.flac", "9001.flac"]
    assert not staging.with_name(f"{staging.name}-duplicates").exists()


def test_a_tail_given_no_settling_never_settles(machine, account, tail):
    """The label go, the sets and Bandcamp hand none, so their name step stops as before."""
    cfg, _script = machine
    staging = _staged(cfg)
    staging.mkdir(parents=True, exist_ok=True)
    for release in (SINGLE, COMPILATION):
        release.write(staging / f"{release.ref}.flac")
    report = sync_land._report(None)
    with pytest.raises(tail_chain.Stop) as stopped:
        tail_chain.name(report, staging, cfg)
    assert stopped.value.error.cause.reason == "rename-incomplete"
    assert _names(staging) == ["1002.flac", "9001.flac"]


#: A row the later release's file answers by its ISRC and the single's does not.
GUEST = Release("5000", isrc=ISRC, artist="Nova Reef")


def test_a_row_only_the_other_file_answers_by_its_isrc_moves_nothing(machine, account, tail):
    """Its own download was refused, and the landing would file the other's file for it."""
    cfg, script = machine
    script.landings[GUEST.ref] = Landing(kind="lossy", offer_lossless=False)
    account(Warmup=(SINGLE, COMPILATION), Peak=(GUEST,))
    envelope = _stopped_as_today(cfg, tail, "1002.flac", "9001.flac")
    assert "alone would not answer Nova Reef - Sun Path" in _row(envelope, "left-in-place")


def test_an_open_question_the_other_file_would_answer_moves_nothing(machine, account, tail):
    """A row still offered is on no list, and the landing files by it all the same."""
    cfg, _script = machine
    (Path(cfg.library.root) / "Music" / "Nova Reef - Sun Path (Dub).flac").write_bytes(b"")
    account(Warmup=(SINGLE, COMPILATION), Peak=(GUEST,))
    envelope = _stopped_as_today(cfg, tail, "1002.flac", "9001.flac")
    listed = Path(_summary(envelope)["list"]).read_text()
    assert GUEST.ref not in listed
    assert "alone would not answer Nova Reef - Sun Path" in _row(envelope, "left-in-place")


def test_a_heart_the_other_file_would_answer_moves_nothing(machine, account, tail, monkeypatch):
    cfg, _script = machine
    account(Warmup=(SINGLE, COMPILATION))
    heart = account_playlists.HeartRow(
        wanted=match.Wanted(artist="Nova Reef", title=TITLE, isrc=ISRC, ref=GUEST.ref),
        hearted=None, ref=GUEST.ref, job_id="hearts",
    )
    monkeypatch.setattr(account_playlists, "hearts", lambda *_args, **_kwargs: (heart,))
    envelope = _stopped_as_today(cfg, tail, "1002.flac", "9001.flac")
    assert "alone would not answer Nova Reef - Sun Path" in _row(envelope, "left-in-place")


def _held_plan(cfg: config.Config) -> list[dict]:
    return [
        {"action": naming_cli.COLLIDES, "path": str(_staged(cfg) / name), "to": NAMED}
        for name in ("1002.flac", "9001.flac")
    ]


def _own_jobs() -> list[str]:
    return [job.job_id for job in _by_key("acquire.download")]


def test_a_row_an_earlier_pass_left_owed_is_read_off_the_list(machine, account, tail):
    """It is in no job of this pass, so only the list the download froze names it."""
    cfg, _script = machine
    account(Warmup=(SINGLE, dataclasses.replace(COMPILATION, title="Night Ferry", tagged=TITLE)))
    exited(drive(["sync", "land"]), ExitCode.PRECONDITION)
    found = one_recording.settle(cfg, "a-pass-with-no-job", _own_jobs(), _held_plan(cfg))
    assert not found.settled
    assert "alone would not answer Aurora Bloom - Night Ferry" in found.left[0].why


def test_a_file_that_changes_while_it_is_compared_is_not_moved(
    machine, account, tail, monkeypatch
):
    cfg, _script = machine
    account(Warmup=(SINGLE, COMPILATION))
    real = decode.pcm_digest

    def digest(path):
        found = real(path)
        os.utime(path, ns=(1, 1))
        return found

    monkeypatch.setattr(decode, "pcm_digest", digest)
    envelope = _stopped_as_today(cfg, tail, "1002.flac", "9001.flac")
    assert "a file changed while they were compared" in _row(envelope, "left-in-place")


def test_a_link_to_one_of_the_downloads_is_not_one_of_them(machine, account, tail):
    """It resolves to a download of the pass, and is a file from outside all the same."""
    cfg, _script = machine
    account(Warmup=(SINGLE, COMPILATION))
    link = _staged(cfg) / "0.flac"
    tail.work[sync_land.RESTAMP] = lambda _job, _item: (
        None if link.is_symlink() else link.symlink_to(_staged(cfg) / "1002.flac")
    )
    envelope = _stopped_as_today(cfg, tail, "0.flac", "1002.flac", "9001.flac")
    assert "0.flac is not a download of this pass" in _row(envelope, "left-in-place")


@pytest.mark.parametrize("change", [
    lambda one: (dataclasses.replace(one, state=jobs.ItemState.FAILED),),
    lambda one: (one, dataclasses.replace(one, item_id="77")),
], ids=["unfinished", "claimed-by-two"])
def test_an_item_that_does_not_settle_whose_file_it_is_names_none(
    machine, account, tail, monkeypatch, change
):
    cfg, _script = machine
    account(Warmup=(SINGLE, COMPILATION))
    real = jobs.items

    def items(store, job_id):
        return tuple(
            each for one in real(store, job_id)
            for each in (change(one) if one.item_id == "1002" else (one,))
        )

    exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)
    (_staged(cfg) / NAMED).rename(_staged(cfg) / "9001.flac")
    COMPILATION.write(_staged(cfg) / "1002.flac")
    monkeypatch.setattr(jobs, "items", items)
    found = one_recording.settle(cfg, "a-pass", _own_jobs(), _held_plan(cfg))
    assert not found.settled
    assert "1002.flac is not a download of this pass" in found.left[0].why


def test_only_an_incomplete_rename_is_handed_on_to_be_settled(machine, tail, monkeypatch):
    """Any other refusal of the naming verb is the chain's end, its plan never read."""
    cfg, _script = machine
    refused = refuse("collection-unreadable", "the collection could not be read", origin=("test",))
    monkeypatch.setattr(tail_chain, "dispatch", lambda _argv: _refused(refused.cause))
    handed: list = []
    with pytest.raises(tail_chain.Stop):
        tail_chain.name(sync_land._report(None), _staged(cfg), cfg, handed.append)
    assert handed == []


def test_an_interrupt_after_a_copy_moved_loses_neither_the_pass_nor_the_copy(
    machine, account, tail, monkeypatch
):
    """The tail's record is kept, less that copy, so the pass continues and names it."""
    cfg, script = machine
    tides = [Release(ref, title="Tide", tone=500, level=n) for ref, n in (("51", 0), ("52", 5))]
    account(Warmup=(SINGLE, COMPILATION, *tides, Release("60", title="Glass Hour", tone=700)))
    real = decode.pcm_digest

    def interrupted(path):
        if path.name == "52.flac":
            raise KeyboardInterrupt
        return real(path)

    monkeypatch.setattr(decode, "pcm_digest", interrupted)
    with pytest.raises(KeyboardInterrupt):
        drive(["sync", "land"])
    assert _names(_staged(cfg)) == ["51.flac", "52.flac", "9001.flac", f"{ARTIST} - Glass Hour.flac"]
    monkeypatch.setattr(decode, "pcm_digest", real)

    (folder,) = cfg.paths.set_aside.iterdir()
    (folder / ".DS_Store").write_bytes(b"clutter")
    (run,) = _land_runs()
    envelope = _to_the_gate("--pass-run", run)
    assert len(script.fetched) == 5, "the continued pass downloaded again"
    assert _names(_aside(cfg, envelope)) == ["1002.flac", "52.flac"]
    assert len(_names(_staged(cfg))) == 3
    rows = [row["detail"] for row in envelope["data"]["checks"] if row["key"].endswith("one-recording")]
    assert any("set aside before it was continued" in row and "1002.flac" in row for row in rows)
    assert not any("before it was continued" in row and "52.flac" in row for row in rows)
    assert not any(".DS_Store" in row for row in rows)
    recorded = sync_night._pass_fields(_summary(envelope))["set_aside"]
    assert {row["file"]: row["kept"] for row in recorded} == {
        "1002.flac": None, "52.flac": "51.flac",
    }


def test_a_row_that_would_gain_another_recording_moves_nothing(machine, account, tail):
    """The compilation's row is tied by its ISRC. The single's file carries none, so
    the row would fall to its names and take a third, different file as well."""
    cfg, _script = machine
    mix = Release("70", title="Sun Path (Original Mix)", tone=610)
    account(Warmup=(SINGLE, mix), Peak=(COMPILATION,))
    envelope = exited(drive(["sync", "land"]), ExitCode.PRECONDITION)
    assert envelope["cause"]["reason"] == "rename-incomplete"
    assert not _aside(cfg, envelope).exists()
    assert "would also answer Aurora Bloom - Sun Path" in _row(envelope, "left-in-place")


def test_names_differing_only_in_case_are_one_name(machine, account, tail):
    cfg, _script = machine
    account(Warmup=(SINGLE, dataclasses.replace(COMPILATION, title="SUN PATH")))
    envelope = _to_the_gate()
    assert _names(_staged(cfg)) == [NAMED]
    assert _names(_aside(cfg, envelope)) == ["1002.flac"]


def test_a_file_already_under_its_name_in_another_spelling_is_one_file(machine, account, tail):
    """A volume that ignores case answers for the target with the file itself: never a second copy."""
    cfg, _script = machine
    account(Warmup=(SINGLE, COMPILATION))
    exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)
    staged = _staged(cfg)
    os.link(staged / NAMED, staged / "9001.flac")
    found = one_recording.settle(cfg, "a-pass", _own_jobs(), _held_plan(cfg)[1:])
    assert (found.settled, found.left) == ([], [])
    assert _names(staged) == ["9001.flac", NAMED]


def test_the_name_row_counts_what_both_runs_renamed(machine, account, tail):
    cfg, _script = machine
    account(Warmup=(
        SINGLE, COMPILATION, Release("60", title="Glass Hour", tone=700),
        Release("61", title="Tide", tone=500),
    ))
    row = _row(_to_the_gate(), "name")
    assert '"renamed": 3' in row and '"count": 3' in row, row


def test_a_download_queue_that_cannot_be_read_settles_nothing(machine, monkeypatch):
    cfg, _script = machine

    def unreadable(*_args):
        raise refuse("collection-unreadable", "the queue is not there", origin=("test",))

    monkeypatch.setattr(sync_land, "_own_downloads", unreadable)
    assert sync_land._one_recording(sync_land._report(None), cfg, "a-pass", {}) is False


def test_a_night_record_names_each_copy_and_where_it_went(machine, account, tail):
    cfg, _script = machine
    account(Warmup=(SINGLE, COMPILATION))
    envelope = _to_the_gate()
    (row,) = sync_night._pass_fields(_summary(envelope))["set_aside"]
    where = str(_aside(cfg, envelope) / "1002.flac")
    assert row == {"file": "1002.flac", "moved_to": where, "kept": "9001.flac"}
    assert sync_night._pass_fields({})["set_aside"] == []


def test_a_fork_under_a_root_reached_by_a_link_leaves_the_set_aside_folder_out(tmp_path, machine):
    cfg, _script = machine
    real = tmp_path / "real-library"
    (real / "Downloads").mkdir(parents=True)
    link = tmp_path / "linked-library"
    link.symlink_to(real, target_is_directory=True)
    linked = dataclasses.replace(
        cfg, library=dataclasses.replace(cfg.library, root=link),
        paths=dataclasses.replace(cfg.paths, download_staging=link / "Downloads"),
    )
    excludes = fork.fork_excludes(linked)
    assert "/Downloads/**" in excludes
    assert "/Downloads-duplicates/**" in excludes
