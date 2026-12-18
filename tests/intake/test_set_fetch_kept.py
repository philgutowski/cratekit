"""U1129: a mix fetched before the account gate is kept for the run that answers it.

A pass over a mix URL whose page names the set stops at
``intake.set.account.confirm`` after its fetch. The recording stays in its
scratch folder with a record beside it, and the run that answers the gate
lends it again, downloading nothing, only when it is provably the same one;
otherwise it fetches afresh as before. Every pass that identifies it removes it.
No test runs ``yt-dlp``: every fetcher here is a fake that counts its calls.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

from cratekit.cli import gates
from cratekit.cli.registry import GateSpec
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import ExitCode, Remedy
from cratekit.intake import cli as intake_cli
from cratekit.intake import cli_identify, fetch
from tests.cli_drive import drive
from tests.intake import test_set_fetch as set_fetch
from tests.intake import test_workers as workers
from tests.intake.test_set_fetch import URL, FakeFetcher, PageWritingFetcher, nothing_left
from tests.intake.test_set_progress import human
from tests.intake.test_workers import job_of, three_tracks

cfg, library, recognised = workers.cfg, workers.library, workers.recognised
scratch_root = set_fetch.scratch_root

#: A made up page, so the set is named from it and the gate fires after the fetch.
PAGE = {"title": "Lantern Hall - Dawn Session", "uploader": "Lantern Hall", "upload_date": "20261102"}

OTHER = "https://soundcloud.example/somebody-else/another-mix"


@pytest.fixture
def paged(monkeypatch) -> PageWritingFetcher:
    fake = PageWritingFetcher(PAGE)
    monkeypatch.setattr(fetch, "fetcher", lambda: fake)
    return fake


def _stopped(recognised) -> str:
    """One ``intake set`` over the URL, stopped at the account gate after its fetch."""
    three_tracks(recognised)
    code, refused = drive(["intake", "set", URL])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    assert refused["cause"]["detail"]["gate"] == intake_cli.ACCOUNT_GATE
    return refused["run_id"]


def _answer(run_id: str, option: str, *extra: str) -> tuple[int, dict]:
    return drive(
        ["run", "decide", run_id, intake_cli.ACCOUNT_GATE, option, "--actor", "a-person", *extra]
    )


def _record(of: str = URL) -> dict:
    return json.loads((fetch.scratch_for(of) / fetch.KEPT_NAME).read_text(encoding="utf-8"))


def _rewrite(of: str = URL, **changed) -> None:
    record = {**_record(of), **changed}
    path = fetch.scratch_for(of) / fetch.KEPT_NAME
    path.write_text(json.dumps(record), encoding="utf-8")


class _Stop(Exception):
    """What a caller raises after setting ``keep``, standing in for the gate."""


def _kept_by_hand(library: Path, fake, address: str = URL) -> Path:
    """Lend ``address`` once and stop as the gate does, keeping the folder."""
    with pytest.raises(_Stop):
        with fetch.fetched(address, library, fake) as got:
            got.keep = True
            raise _Stop
    return fetch.scratch_for(address)


def _lent(library: Path, fake, address: str = URL) -> bool:
    """Lend ``address`` once to its end; whether the lend reused a kept recording."""
    with fetch.fetched(address, library, fake) as got:
        assert got.path.is_file()
        reused = got.reused
    assert not fetch.scratch_for(address).exists()
    return reused


# The brief's scenarios, through the verb


def test_a_stop_at_the_account_gate_keeps_the_fetched_mix(cfg, library, recognised, paged):
    _stopped(recognised)
    folder = fetch.scratch_for(URL)
    record = _record()
    assert record["address"] == URL
    assert record["file"] == "fetched.mp3"
    assert record["page"] == PAGE
    assert record["size"] == (folder / "fetched.mp3").stat().st_size
    assert 0 <= time.time() - record["fetched_at"] < 60
    # The gate is asked before recognition, so nothing was spent to stop.
    assert recognised.requests == []


def test_apply_with_continue_reuses_the_kept_mix_and_downloads_nothing(
    cfg, library, recognised, paged
):
    run_id = _stopped(recognised)
    code, envelope = _answer(run_id, "apply", "--continue")
    assert code == int(ExitCode.OK), envelope
    assert len(paged.asked) == 1, "the continued run called the fetcher again"
    assert len(recognised.requests) == 3
    assert job_of(envelope["data"]["job_id"]).payload[intake_cli.PAGE] == PAGE
    assert nothing_left()


def test_the_verb_rerun_with_its_run_reuses_the_kept_mix(cfg, library, recognised, paged):
    run_id = _stopped(recognised)
    assert _answer(run_id, "apply")[0] == int(ExitCode.OK)
    code, envelope = drive(["--run", run_id, "intake", "set", URL])
    assert code == int(ExitCode.OK), envelope
    assert len(paged.asked) == 1
    assert nothing_left()


def test_a_kept_mix_whose_file_was_deleted_is_fetched_again(cfg, library, recognised, paged):
    run_id = _stopped(recognised)
    (fetch.scratch_for(URL) / "fetched.mp3").unlink()
    code, envelope = _answer(run_id, "apply", "--continue")
    assert code == int(ExitCode.OK), envelope
    assert len(paged.asked) == 2
    assert nothing_left()


def test_abort_with_continue_removes_the_kept_mix(cfg, library, recognised, paged):
    run_id = _stopped(recognised)
    code, envelope = _answer(run_id, "abort", "--continue")
    assert code == int(ExitCode.OK), envelope
    assert len(paged.asked) == 1
    assert nothing_left()


def test_a_pass_refused_after_recognition_still_removes_the_kept_mix(
    cfg, library, recognised, paged
):
    run_id = _stopped(recognised)
    recognised.answers[:] = [ConnectionError("down")] * 3
    code, envelope = _answer(run_id, "apply", "--continue")
    assert code == int(ExitCode.UPSTREAM_UNAVAILABLE), envelope
    assert envelope["cause"]["reason"] == "intake-recognition-failed"
    assert len(paged.asked) == 1
    assert nothing_left()


def test_a_second_stop_at_the_gate_keeps_it_aged_from_its_download(
    cfg, library, recognised, paged
):
    run_id = _stopped(recognised)
    first = _record()
    code, refused = drive(["--run", run_id, "intake", "set", URL])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    assert len(paged.asked) == 1
    assert _record()["fetched_at"] == first["fetched_at"]


def test_refresh_asks_recognition_again_and_downloads_nothing(cfg, library, recognised, paged):
    run_id = _stopped(recognised)
    assert _answer(run_id, "apply")[0] == int(ExitCode.OK)
    code, envelope = drive(["--run", run_id, "intake", "set", URL, "--refresh"])
    assert code == int(ExitCode.OK), envelope
    assert len(paged.asked) == 1
    assert len(recognised.requests) == 3
    assert nothing_left()


def test_the_continued_run_says_it_reused_the_mix_and_says_no_fetching(
    cfg, library, recognised, paged
):
    run_id = _stopped(recognised)
    assert _answer(run_id, "apply")[0] == int(ExitCode.OK)
    code, _out, err = human(["--run", run_id, "intake", "set", URL])
    assert code == int(ExitCode.OK), err
    assert err[0].startswith("fetched: reused 0.0 MB"), err
    assert not [one for one in err if one.startswith("fetching:")]


def test_the_stopped_run_says_what_it_kept(cfg, library, recognised, paged):
    three_tracks(recognised)
    code, _out, err = human(["intake", "set", URL])
    assert code == int(ExitCode.DECISION_REQUIRED), err
    assert any(one.startswith("kept: 0.0 MB for the run that answers the gate") for one in err)



def test_a_stale_answer_at_the_gate_keeps_the_mix_for_the_next_answer(
    cfg, library, recognised, monkeypatch
):
    """A page with no upload day is named on the landing day, so a day that moves
    between the stop and the answer moves the plan: the gate refuses the answer
    stale and waits for another, and the recording waits with it."""
    from datetime import date

    from cratekit.intake import set_playlist

    undated = {key: value for key, value in PAGE.items() if key != "upload_date"}
    fake = PageWritingFetcher(undated)
    monkeypatch.setattr(fetch, "fetcher", lambda: fake)
    monkeypatch.setattr(set_playlist, "today", lambda: date(2026, 11, 2))
    three_tracks(recognised)
    dated = ["--set-date", "2026-11"]
    code, refused = drive(["intake", "set", URL, *dated])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    run_id = refused["run_id"]
    assert _answer(run_id, "apply")[0] == int(ExitCode.OK)
    monkeypatch.setattr(set_playlist, "today", lambda: date(2026, 11, 3))
    code, refused = drive(["--run", run_id, "intake", "set", URL, *dated])
    assert code == int(ExitCode.DECISION_STALE), refused
    assert (fetch.scratch_for(URL) / fetch.KEPT_NAME).is_file()
    assert _answer(run_id, "apply")[0] == int(ExitCode.OK)
    code, envelope = drive(["--run", run_id, "intake", "set", URL, *dated])
    assert code == int(ExitCode.OK), envelope
    assert len(fake.asked) == 1
    assert nothing_left()

# Only the account gate keeps it


def _gate_named(name: str) -> gates.DecisionRequired:
    spec = GateSpec(name=name, options=("apply", "abort"), prompt="?", explicit=True)
    return gates.DecisionRequired(spec, "run-1")


@pytest.mark.parametrize(
    "raised",
    [
        pytest.param(lambda: _gate_named("some.other.gate"), id="another-gate"),
        pytest.param(
            lambda: refuse(
                "intake-recognition-failed",
                "a refusal that names the gate but is not waiting on it",
                remedy=Remedy.RETRY_LATER,
                origin=("tests",),
                detail={"gate": intake_cli.ACCOUNT_GATE},
            ),
            id="not-a-decision",
        ),
    ],
)
def test_another_gate_or_a_refusal_not_waiting_does_not_keep_the_mix(cfg, library, fetcher_fake, raised):
    with pytest.raises(CratekitError):
        with cli_identify._recording(
            cfg, URL, None, keep_at=frozenset({intake_cli.ACCOUNT_GATE})
        ):
            raise raised()
    assert nothing_left()


def test_the_account_gate_waiting_keeps_the_mix(cfg, library, fetcher_fake):
    with pytest.raises(CratekitError):
        with cli_identify._recording(
            cfg, URL, None, keep_at=frozenset({intake_cli.ACCOUNT_GATE})
        ):
            raise _gate_named(intake_cli.ACCOUNT_GATE)
    assert (fetch.scratch_for(URL) / fetch.KEPT_NAME).is_file()


@pytest.fixture
def fetcher_fake(monkeypatch) -> FakeFetcher:
    fake = FakeFetcher()
    monkeypatch.setattr(fetch, "fetcher", lambda: fake)
    return fake


# Reused only when provably the same one


def test_a_kept_mix_is_lent_once_then_removed(cfg, library):
    fake = PageWritingFetcher(PAGE)
    folder = _kept_by_hand(library, fake)
    with fetch.fetched(URL, library, fake) as got:
        assert got.reused and got.page == PAGE
        assert got.path == folder / "fetched.mp3"
        # Consumed before it is lent, so the pass that reuses it removes it.
        assert not (folder / fetch.KEPT_NAME).exists()
    assert len(fake.asked) == 1
    assert not folder.exists()


@pytest.mark.parametrize("left", ["fetched.mp3.part", "fetched.webm.part-Frag3", "fetched.mp3.ytdl"])
def test_a_partial_download_beside_a_kept_mix_is_never_reused(cfg, library, left):
    fake = FakeFetcher()
    folder = _kept_by_hand(library, fake)
    (folder / left).write_bytes(b"half")
    assert not _lent(library, fake)
    assert len(fake.asked) == 2


def test_the_bound_runs_from_the_download(cfg, library):
    fake = FakeFetcher()
    bound = fetch.KEPT_HOURS * 3600
    _kept_by_hand(library, fake)
    _rewrite(fetched_at=time.time() - bound + 120)
    assert _lent(library, fake), "a kept mix inside the bound is reused"
    _kept_by_hand(library, fake)
    _rewrite(fetched_at=time.time() - bound - 120)
    assert not _lent(library, fake), "a kept mix past the bound is fetched again"
    assert len(fake.asked) == 3


def _same_size_other_bytes(folder: Path) -> None:
    # The fake lands seventeen bytes; these are seventeen others.
    replaced = b"ID3 a fetched mux"
    assert len(replaced) == (folder / "fetched.mp3").stat().st_size
    (folder / "fetched.mp3").write_bytes(replaced)


def _longer(folder: Path) -> None:
    with (folder / "fetched.mp3").open("ab") as handle:
        handle.write(b"more")


def _page_moved(folder: Path) -> None:
    (folder / f"fetched{fetch.INFO_SUFFIX}").write_text(
        json.dumps({**PAGE, "title": "Lantern Hall - Dusk Session"}), encoding="utf-8"
    )


def _record_unreadable(folder: Path) -> None:
    (folder / fetch.KEPT_NAME).write_text("{not json", encoding="utf-8")


def _record_for_another(folder: Path) -> None:
    _rewrite(address=OTHER)


def _record_escapes(folder: Path) -> None:
    # The same bytes beside the folder, so only the name check refuses it.
    (folder.parent / "elsewhere.mp3").write_bytes((folder / "fetched.mp3").read_bytes())
    _rewrite(file="../elsewhere.mp3")


def _record_names_itself(folder: Path) -> None:
    _rewrite(file=fetch.KEPT_NAME)


def _future(folder: Path) -> None:
    _rewrite(fetched_at=time.time() + 3600)


def _linked(folder: Path) -> None:
    target = folder.parent / "elsewhere.mp3"
    (folder / "fetched.mp3").rename(target)
    os.symlink(target, folder / "fetched.mp3")


@pytest.mark.parametrize(
    "change",
    [
        _same_size_other_bytes,
        _longer,
        _page_moved,
        _record_unreadable,
        _record_for_another,
        _record_escapes,
        _record_names_itself,
        _future,
        _linked,
    ],
)
def test_a_kept_mix_that_is_not_provably_the_same_is_fetched_again(cfg, library, change):
    fake = PageWritingFetcher(PAGE)
    folder = _kept_by_hand(library, fake)
    change(folder)
    assert not _lent(library, fake)
    assert len(fake.asked) == 2


def test_another_address_never_reuses_a_kept_mix_and_leaves_it(cfg, library):
    fake = FakeFetcher()
    folder = _kept_by_hand(library, fake)
    assert not _lent(library, fake, OTHER)
    assert [url for url, _ in fake.asked] == [URL, OTHER]
    assert (folder / fetch.KEPT_NAME).is_file(), "a kept mix inside the bound is left"


def test_a_record_that_cannot_be_written_removes_the_folder(cfg, library):
    class Blocked(FakeFetcher):
        def fetch(self, url, directory):
            (directory / f"{fetch.KEPT_NAME}.new").mkdir()
            return super().fetch(url, directory)

    assert _kept_by_hand(library, Blocked()).exists() is False


# Nothing waits indefinitely


def test_any_fetch_removes_another_addresses_kept_mix_past_the_bound(cfg, library):
    fake = FakeFetcher()
    folder = _kept_by_hand(library, fake)
    _rewrite(fetched_at=time.time() - fetch.KEPT_HOURS * 3600 - 120)
    _lent(library, fake, OTHER)
    assert not folder.exists()


def test_the_sweep_leaves_a_folder_with_no_record_and_never_follows_a_link(
    cfg, library, tmp_path
):
    """A folder with no record is a pass under way or one a killed process left
    (R-543), and a link may lead anywhere, so neither is removed."""
    fake = FakeFetcher()
    killed = scratch_root() / "0123456789abcdef"
    killed.mkdir(parents=True)
    (killed / "fetched.mp3").write_bytes(b"what a killed process left")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / fetch.KEPT_NAME).write_text(json.dumps({"fetched_at": 0}), encoding="utf-8")
    os.symlink(outside, scratch_root() / "fedcba9876543210")
    _lent(library, fake, OTHER)
    assert (killed / "fetched.mp3").is_file()
    assert (outside / fetch.KEPT_NAME).is_file()
