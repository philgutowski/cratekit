"""U1202: a set playlist is proven downloaded by the library holding its tracks, as one part of the sync.

Driven through the real dispatcher on a disposable database, real FLACs under
the music folder, a catalogue from memory and the strict account. Both the
``organize`` set step and ``crate export archive`` with no name ask the one
proof, so each fact here is asked of both where they could disagree. D1 applies.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from cratekit.cli import gates, sync_owned_step
from cratekit.core import secrets, session
from cratekit.export import set_proof
from cratekit.label import catalogue
from cratekit.modules.outbound import ledger, sets
from cratekit.organize import account as account_area
from cratekit.organize import cli as organize_cli
from cratekit.organize import filing
from cratekit.sync import mark_cli, mark_record
from tests._containers import synth_container
from tests.cli_drive import drive
from tests.label_fakes import (
    FakePagedPlaylist,
    StalePlaylist,
    UnreadableCatalogue,
    catalogue_factory,
)
from tests.test_export_set import ARCHIVE as ARCHIVE_GATE
from tests.test_export_set import ROWS, _tagged
from tests.test_intake_missing import tombstone
from tests.test_intake_missing_search import Hit
from tests.test_organize import (
    ACCOUNT_GATE,
    ARCHIVE,
    ASKED,
    OK,
    SET_BUILD,
    SET_NAME,
    STALE,
    _again,
    _decided,
    _inspiration,
    _ok,
    _refused,
    _steps,
    _two_acts,
)
from tests.test_organize import _platform_seams as _platform_seams  # noqa: PLC0414 - autouse
from tests.test_organize import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_organize import machine as machine  # noqa: PLC0414 - fixture
from tests.test_organize import seams as seams  # noqa: PLC0414 - fixture
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414 - fixture

ONLY_SETS = ["organize", "--only", "sets"]
#: The four rows the account matched, by the identifiers its search gave them.
IDS = tuple(f"tid-{n}" for n in range(1, 5))
NAMES = {ref: f"{artist} - {title}" for ref, (artist, title) in zip(IDS, ROWS[:4], strict=True)}


@pytest.fixture(scope="module")
def silence(tmp_path_factory) -> Path:
    return synth_container(tmp_path_factory.mktemp("synth"), ".flac")


class Typed:
    """A typed list built on the account, with no intake file and no INSPIRATION playlist."""

    def __init__(self, seams, silence: Path) -> None:
        self.cfg, self.fake, self.held = seams
        self.silence = silence
        session.record_acknowledgment(self.cfg, terminal=lambda: True)
        self.tracklist = Path(self.cfg.library.root).parent / "lists" / f"{SET_NAME}.txt"
        self.tracklist.parent.mkdir(parents=True, exist_ok=True)
        self.tracklist.write_text("".join(f"{a} - {t}\n" for a, t in ROWS), encoding="utf-8")

    def built(self, *extra: str) -> tuple[int, dict]:
        """``export set`` answered, and its playlist listing what the account holds after it."""
        done = _two_acts(["export", "set", str(self.tracklist), *extra], SET_BUILD)
        self.remote = ledger.set_playlist(self.cfg, SET_NAME).remote_id
        self.lists(*self.held.playlists[self.remote])
        return done

    @property
    def music(self) -> Path:
        return Path(self.cfg.library.root) / self.cfg.library.music_dir

    def lists(self, *refs: str, declared: int | None = None, more: tuple = ()) -> None:
        """What the playlist lists now, and the count the service declares beside it."""
        rows = [Hit(ref, *ROWS[int(ref[4:]) - 1]) for ref in refs]
        rows.extend(more)
        self.fake.playlists[self.remote] = FakePagedPlaylist(rows, declared=declared)

    def file_of(self, ref: str) -> Path:
        artist, title = ROWS[int(ref[4:]) - 1]
        return self.music / f"04A - 126 - {artist} - {title}.flac"

    def holds(self, *refs: str) -> None:
        for ref in refs:
            artist, title = ROWS[int(ref[4:]) - 1]
            _tagged(self.silence, self.file_of(ref), artist=artist, title=f"04A - 126 - {title}")

    def step(self) -> dict:
        return _steps(_ok([*ONLY_SETS, "--report"]), account_area.AREA)[ARCHIVE]

    def items(self) -> list[dict]:
        """What ``crate export archive`` with no name plans, at its gate or with none."""
        _code, envelope = drive(["export", "archive"])
        shown = (envelope.get("cause") or {}).get("detail") or {}
        return (shown.get("shown") or envelope["data"])["items"]

    def asked(self) -> list[str]:
        return [ref for ref in self.fake.playlists_asked_for if ref == self.remote]


def unbuilt(seams, silence) -> Typed:
    """The same world before ``export set`` ran, for a build that goes another way."""
    return Typed(seams, silence)


@pytest.fixture
def typed(seams, silence) -> Typed:
    made = unbuilt(seams, silence)
    assert made.built()[0] == OK
    return made


def _apply(argv: list[str] = ONLY_SETS, gate: str = ACCOUNT_GATE) -> dict:
    run_id = _refused(argv, gate)["run_id"]
    _decided(run_id, gate)
    code, done = _again(run_id, argv)
    assert code == OK, done
    return done


def _filed(typed: Typed) -> str:
    return typed.held.folder_names.get(typed.held.placed.get(typed.remote, ""), "")


# The library's proof


def test_a_typed_list_whose_every_track_the_library_holds_is_filed_and_plans_nothing_again(typed):
    typed.holds(*IDS)
    step = typed.step()
    assert step["state"] == "planned", step
    assert "proven by the library, which holds 4 of the 4 track(s) on its playlist" in step["detail"]
    assert typed.held.offers_asked == [], "no track is missing, so the account was asked nothing"
    _apply()
    year = ledger.set_playlist(typed.cfg, SET_NAME).year
    assert _filed(typed) == f"Downloaded Sets {year}"
    taken = mark_record.MarkRecord(typed.cfg).taken()[typed.remote]
    # THE SET'S OWN NAME IS THE PASS, so ``sync unmark --pass <set>`` finds it.
    assert (taken.by, taken.how) == (SET_NAME, mark_record.BY_SET)
    moves, asked = list(typed.held.moves), len(typed.asked())
    step = typed.step()
    assert (step["state"], step["detail"]) == ("nothing", "already archived and marked"), step
    assert typed.held.moves == moves
    assert len(typed.asked()) == asked, "an archived set lists its playlist no more"


def test_a_list_one_track_short_stays_where_it_is_and_names_the_track(typed):
    typed.holds(*IDS[:3])
    step = typed.step()
    assert step["state"] == "listed", step
    assert "the library holds 3 of the 4 track(s) on its playlist and lacks 1" in step["detail"]
    assert NAMES["tid-4"] in step["detail"]
    assert NAMES["tid-1"] not in step["detail"], "a track held is not named as lacked"
    assert step["counts"] == {"held": 3, "listed": 4, "lacks": 1, "without": 0}
    assert "crate organize --only sets files it once that is so" in step["detail"]
    assert typed.held.offers_asked == ["tid-4"]
    (item,) = typed.items()
    assert (item["action"], item["why"]) == ("waiting", step["detail"])
    code, done = drive([*ONLY_SETS, "--if-writes"])
    assert (code, done["outcome"]) == (OK, "no_op"), done
    assert _filed(typed) == ""


def test_a_list_nothing_of_which_is_held_asks_the_account_about_one_track_alone(typed):
    step = typed.step()
    assert step["state"] == "listed", step
    assert all(name in step["detail"] for name in NAMES.values()), step
    assert typed.held.offers_asked == ["tid-1"], "one track still offered already keeps it waiting"


def test_a_track_the_service_withdrew_does_not_hold_the_set_and_is_named(typed):
    typed.holds(*IDS[:3])
    typed.held.withdrawn = {"tid-4"}
    step = typed.step()
    assert step["state"] == "planned", step
    assert f"{NAMES['tid-4']} ({set_proof.WITHDRAWN})" in step["detail"]
    assert {
        "id": "tid-4", "kind": "track", "name": NAMES["tid-4"], "action": set_proof.WITHOUT,
        "why": set_proof.WITHDRAWN,
    } in step["plan"]
    assert [one for one in typed.items() if one["action"] == set_proof.WITHOUT], "the other verb too"


def test_a_withdrawn_track_beside_one_still_offered_leaves_the_set_waiting_with_both_named(typed):
    typed.holds("tid-1", "tid-2")
    typed.held.withdrawn = {"tid-3"}
    step = typed.step()
    assert step["state"] == "listed", step
    assert f"lacks 1: {NAMES['tid-4']}" in step["detail"]
    assert f"not waited for: {NAMES['tid-3']} ({set_proof.WITHDRAWN})" in step["detail"]


def test_a_track_the_service_will_not_say_it_offers_still_keeps_the_set_waiting(typed):
    typed.holds(*IDS[:3])
    typed.held.offer_unknown = {"tid-4"}
    step = typed.step()
    assert step["state"] == "listed", step
    assert "lacks 1" in step["detail"]


def test_a_track_deleted_on_purpose_does_not_hold_the_set_and_is_named(typed):
    typed.holds(*IDS)
    # A TRACK THAT RESEMBLES NOTHING ELSE: tombstones are asked last, so a near title never is.
    typed.lists(*IDS, more=(Hit("tid-9", "Nova Reef", "Tide"),))
    assert typed.step()["state"] == "listed"
    typed.held.offers_asked.clear()
    tombstone(typed.cfg, "Nova Reef", "Tide")
    step = typed.step()
    assert step["state"] == "planned", step
    assert f"Nova Reef - Tide ({set_proof.DELETED})" in step["detail"]
    assert typed.held.offers_asked == []


def test_a_track_struck_from_the_list_is_named_by_the_name_it_was_added_under(typed):
    typed.holds(*IDS[:3])
    typed.lists(*IDS[:3])
    step = typed.step()
    assert step["state"] == "planned", step
    assert "holds 3 of the 3 track(s)" in step["detail"]
    assert f"{NAMES['tid-4']} ({set_proof.TAKEN_OFF})" in step["detail"]


def test_a_withdrawn_track_the_service_counts_and_does_not_list_is_named_and_not_waited_for(typed):
    typed.holds(*IDS[:3])
    typed.lists(*IDS[:3], declared=4)
    typed.held.withdrawn = {"tid-4"}
    step = typed.step()
    assert step["state"] == "planned", step
    assert f"{NAMES['tid-4']} ({set_proof.WITHDRAWN})" in step["detail"]
    assert "the service counting 1 more it does not list" in step["detail"]


def test_a_track_counted_and_not_listed_that_nothing_names_keeps_the_set_waiting(typed):
    typed.holds(*IDS)
    typed.lists(*IDS, declared=5)
    step = typed.step()
    assert step["state"] == "listed", step
    assert "the service counts 1 more it does not list" in step["detail"]


def test_a_track_listed_with_no_title_is_never_read_as_held(typed):
    typed.holds(*IDS)
    typed.lists(*IDS, more=(Hit("tid-8", "Nova Reef", ""),))
    step = typed.step()
    assert step["state"] == "listed", step
    assert "holds 4 of the 5" in step["detail"] and "Nova Reef" in step["detail"]


def test_a_track_the_service_would_not_add_is_named_on_the_plan(seams, silence):
    typed = unbuilt(seams, silence)
    typed.held.unaddable = {"tid-4"}
    assert typed.built()[0] == OK
    typed.holds(*IDS[:3])
    step = typed.step()
    assert step["state"] == "planned", step
    assert f"{NAMES['tid-4']} ({set_proof.NOT_ADDED})" in step["detail"]
    assert "tid-4" in [one["id"] for one in step["plan"] if one["action"] == set_proof.WITHOUT]


def test_a_list_the_build_stopped_part_way_through_waits_until_it_is_finished(
    seams, silence, monkeypatch
):
    monkeypatch.setattr(sets, "CHUNK", 3)
    typed = unbuilt(seams, silence)
    typed.held.fail_on, typed.held.provider_error = frozenset({"tid-4"}), True
    assert typed.built()[0] != OK
    typed.holds(*IDS[:3])
    step = typed.step()
    assert step["state"] == "listed", step
    assert f"stopped before adding 1: {NAMES['tid-4']}" in step["detail"]
    typed.held.fail_on = frozenset()
    assert typed.built()[0] == OK
    typed.holds("tid-4")
    assert typed.step()["state"] == "planned"
    assert dict(ledger.set_playlist(typed.cfg, SET_NAME).names) == NAMES, "the first three kept"


@pytest.mark.parametrize("since", ["corrected", "pruned", "no longer found", "withdrawn"])
def test_a_half_built_list_that_owes_nothing_any_more_stops_waiting(
    seams, silence, monkeypatch, since
):
    """A rerun with nothing left to add settles what the stopped one never reached."""
    monkeypatch.setattr(sets, "CHUNK", 3)
    typed = unbuilt(seams, silence)
    typed.held.fail_on, typed.held.provider_error = frozenset({"tid-4"}), True
    assert typed.built()[0] != OK
    typed.holds(*IDS[:3])
    assert typed.step()["state"] == "listed"
    if since == "withdrawn":
        typed.held.withdrawn = {"tid-4"}
    else:
        if since == "no longer found":
            typed.fake.searches.pop(ROWS[3])
        else:
            typed.tracklist.write_text("".join(f"{a} - {t}\n" for a, t in ROWS[:3]), encoding="utf-8")
        assert typed.built(*(["--prune"] if since == "pruned" else []))[0] == OK
    step = typed.step()
    assert step["state"] == "planned", step
    assert (f"{NAMES['tid-4']} ({set_proof.WITHDRAWN})" in step["detail"]) == (since == "withdrawn")


def test_a_track_a_prune_took_off_is_not_one_the_build_never_reached(typed):
    ledger.forget_set_tracks(typed.cfg, SET_NAME, ["tid-4"])
    typed.lists(*IDS[:3])
    typed.holds(*IDS[:3])
    step = typed.step()
    assert step["state"] == "planned" and NAMES["tid-4"] not in step["detail"], step


@pytest.mark.parametrize("nested", [False, True])
def test_a_set_a_person_put_in_a_folder_of_their_own_is_left_there(typed, nested):
    typed.holds(*IDS)
    folder, called = typed.held.create_folder("My Warmups"), "My Warmups"
    if nested:
        folder, called = typed.held.nest_folder("Opening", folder), "My Warmups / Opening"
    typed.held.placed[typed.remote] = folder
    step = typed.step()
    assert step["state"] == "listed", step
    assert f"in the folder {called!r}, where a person put it, so it is left there" in step["detail"]


def test_a_set_an_archive_moved_and_never_marked_is_recorded_where_it_is(typed):
    typed.holds(*IDS)
    year = ledger.set_playlist(typed.cfg, SET_NAME).year
    typed.held.placed[typed.remote] = typed.held.create_folder(f"Downloaded Sets {year}")
    step = typed.step()
    assert step["state"] == "planned", step
    assert step["detail"].startswith("record it as taken where it is"), step


def test_another_version_of_a_track_is_never_read_as_held(typed):
    typed.holds(*IDS[:3])
    artist, title = ROWS[3]
    other = typed.music / f"04A - 126 - {artist} - other.flac"
    _tagged(typed.silence, other, artist=artist, title=f"04A - 126 - {title} (Nova Remix)")
    step = typed.step()
    assert step["state"] == "listed", step
    assert "lacks 1" in step["detail"] and "version" in step["detail"]


def test_a_playlist_that_lists_nothing_proves_nothing(typed):
    typed.holds(*IDS)
    typed.lists()
    step = typed.step()
    assert step["state"] == "listed", step
    assert "its playlist lists no track" in step["detail"]


def test_a_list_whose_every_track_was_withdrawn_unheld_is_not_called_downloaded(typed):
    """Something else is held, so the library was read: none of this list ever was."""
    typed.lists("tid-1", "tid-2")
    typed.holds("tid-4")
    typed.held.withdrawn = {"tid-1", "tid-2"}
    step = typed.step()
    assert step["state"] == "listed", step
    assert "the library holds 0 of the 2 track(s)" in step["detail"]


# Unread is never proven


def _unmounted(typed: Typed, _monkeypatch) -> None:
    shutil.rmtree(typed.music)


def _no_file(typed: Typed, _monkeypatch) -> None:
    for path in typed.music.rglob("*"):
        if path.is_file():
            path.unlink()


def _walk_fails(_typed: Typed, monkeypatch) -> None:
    def broken(*_args, **_kwargs):
        raise OSError(5, "Input/output error")

    monkeypatch.setattr(mark_cli.OwnedNow, "__init__", broken)


@pytest.mark.parametrize("unread", [_unmounted, _no_file, _walk_fails])
def test_an_unreadable_library_waits_says_so_and_archives_nothing(typed, monkeypatch, unread):
    typed.holds(*IDS)
    run_id = _refused([*ONLY_SETS, "--if-writes"], ACCOUNT_GATE)["run_id"]
    unread(typed, monkeypatch)
    before = len(typed.asked())
    step = typed.step()
    assert step["state"] == "listed", step
    assert "whether the library holds its tracks could not be read" in step["detail"]
    assert step["reason"] == "library-volume-unmounted", step
    if unread is _unmounted:
        assert len(typed.asked()) == before, "an unmounted library asked the account"
    (item,) = typed.items()
    assert item["action"] == "waiting"
    done = _apply(["export", "archive"], ARCHIVE_GATE)
    assert "export-archive-backfill-refused" in [one["code"] for one in done["warnings"]]
    # A PLAN THAT COULD NOT READ WITHDRAWS NO GATE an earlier run left waiting.
    code, done = _again(run_id, [*ONLY_SETS, "--if-writes"])
    assert code == OK, done
    (said,) = [w["message"] for w in done["warnings"] if w["code"] == organize_cli.NOTHING_TO_WRITE]
    assert said.endswith("so no offer is withdrawn")
    assert gates.waiting(gates.load(run_id)) is not None
    assert _filed(typed) == ""


def test_a_playlist_that_cannot_be_listed_waits_and_archives_nothing(typed, monkeypatch):
    typed.holds(*IDS)
    monkeypatch.setattr(catalogue, "resolve", catalogue_factory(UnreadableCatalogue()))
    step = typed.step()
    assert step["state"] == "listed", step
    assert step["reason"] and "could not be read" in step["detail"]


def test_a_credential_store_that_cannot_be_read_waits_and_refuses_no_other_step(typed, monkeypatch):
    def broken(_cfg):
        raise secrets.CredentialIndexUnusable("the credential index could not be read")

    monkeypatch.setattr(catalogue, "resolve", broken)
    step = typed.step()
    assert (step["state"], step["reason"]) == ("listed", "credential-missing"), step


class _Chain:
    """What :func:`sync_owned_step.plan_sets` writes on a pass."""

    def __init__(self) -> None:
        self.summary: dict = {}
        self.notes: list[tuple] = []

    def note(self, *said) -> None:
        self.notes.append(said)


def test_a_pass_that_could_not_read_names_its_own_run_still_waiting(typed, monkeypatch):
    """The real verb both times: the waiting run is kept, so it is named and no second is made."""
    monkeypatch.setattr(sync_owned_step, "_dispatch", lambda _chain, argv: drive(argv))
    typed.holds(*IDS)
    first = sync_owned_step.plan_sets(_Chain())
    assert first["state"] == sync_owned_step.WAITING, first
    monkeypatch.setattr(catalogue, "resolve", catalogue_factory(UnreadableCatalogue()))
    chain = _Chain()
    second = sync_owned_step.plan_sets(chain)
    assert (second["state"], second["run"], second["gate"]) == (
        sync_owned_step.UNPLANNED, first["run"], ACCOUNT_GATE)
    ((_note, status, said),) = chain.notes
    assert status == "warn" and "no gate waits" not in said
    assert f"run {first['run']} still waits at {ACCOUNT_GATE}" in said
    assert "plan it again under that run once it can be read" in said


# The earlier proofs hold alone


def test_an_inspiration_playlist_proves_the_set_with_no_library_match_asked(typed, monkeypatch):
    def tripwire(*_args, **_kwargs):
        raise AssertionError("the library was asked for a set its INSPIRATION playlist proves")

    _inspiration(typed.cfg, SET_NAME)
    monkeypatch.setattr(mark_cli.OwnedNow, "__init__", tripwire)
    step = typed.step()
    assert step["state"] == "planned", step
    assert f"proven by the INSPIRATION playlist {SET_NAME}" in step["detail"]
    assert typed.asked() == [] and typed.held.offers_asked == []


# The two verbs and the gate


def test_export_archive_with_no_name_files_the_same_set_by_the_same_proof(typed):
    typed.holds(*IDS)
    assert [one["action"] for one in typed.items()] != ["waiting"]
    _apply(["export", "archive"], ARCHIVE_GATE)
    assert _filed(typed).startswith("Downloaded Sets ")
    (item,) = typed.items()
    assert item["action"] == set_proof.ARCHIVED


def test_the_plan_applied_is_the_plan_the_gate_showed(typed):
    typed.holds(*IDS[:3])
    typed.held.withdrawn = {"tid-4"}
    shown = _refused(ONLY_SETS, ACCOUNT_GATE)
    _decided(shown["run_id"], ACCOUNT_GATE)
    code, done = _again(shown["run_id"], ONLY_SETS)
    assert code == OK, done
    assert _filed(typed).startswith("Downloaded Sets ")


@pytest.mark.parametrize("moved", ["lacks", "without"])
def test_an_answer_over_one_reading_of_the_library_never_applies_another(typed, moved):
    typed.holds(*IDS)
    run_id = _refused(ONLY_SETS, ACCOUNT_GATE)["run_id"]
    _decided(run_id, ACCOUNT_GATE)
    typed.file_of("tid-4").unlink()
    if moved == "without":
        typed.held.withdrawn = {"tid-4"}
    code, done = _again(run_id, ONLY_SETS)
    assert code in (OK, STALE, ASKED), done
    assert code != OK, done
    assert _filed(typed) == ""


# What the filing says, and what the pass leaves waiting


def test_the_filings_line_says_what_a_set_waits_for_and_the_command_that_files_it():
    assert "the library holding its tracks" in filing.SET_STEP
    assert "crate organize --only sets" in filing.SET_STEP


def test_a_recorded_name_survives_the_round_trip_and_a_record_without_one_reads(typed):
    recorded = ledger.set_playlist(typed.cfg, SET_NAME)
    assert dict(recorded.names) == NAMES


def test_a_set_playlist_served_stale_keeps_the_set_waiting_and_says_so(typed):
    """R-2939. What it served was counted as the whole playlist."""
    typed.holds(*IDS)
    typed.lists(*IDS)
    typed.fake.playlists[typed.remote] = StalePlaylist(
        typed.fake.playlists[typed.remote]._tracks, served=2
    )
    step = typed.step()
    assert step["state"] == "listed", step
    assert f"declares {len(IDS)} track(s) and served 2" in step["detail"]
    assert "run crate organize again" in step["detail"]
    assert "does not list" not in step["detail"]
