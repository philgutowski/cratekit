"""R-837: a set becomes a private playlist on the account, and is archived, through the real
dispatcher with catalogue and account faked; a real account is attended."""

from __future__ import annotations

import ast
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from cratekit.acquire import match
from cratekit.cli import gates, registry
from cratekit.core import review, tags
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.export import set_cli, set_frozen
from cratekit.intake import candidates
from cratekit.label import catalogue
from cratekit.label.catalogue import AccountPlaylist
from cratekit.modules.outbound import ledger, sets
from cratekit.sync import mark_record
from cratekit.sync import playlists as sync_playlists
from tests import outbound_fakes
from tests._containers import synth_container
from tests.cli_drive import drive
from tests.label_fakes import FakeCatalogue, UnreadableCatalogue, catalogue_factory
from tests.test_intake_missing_search import Hit
from tests.test_label_workers import installed as installed  # noqa: PLC0414 - fixture
from tests.test_outbound_stale_count import lagged, said_stale
from tests.test_outbound_workers import _asked
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414
from tests.test_outbound_workers import bind as bind_account

BUILD = "export.set.confirm"
ARCHIVE = "export.archive.confirm"
NAME = "Warehouse Night"

#: Five rows. The provider's search names four exactly and nothing for the fifth.
ROWS = tuple((f"Artist {n}", f"Title {n}") for n in ("One", "Two", "Three", "Four", "Five"))
FIVE = ROWS[4]
SEARCHES = {
    (artist, title): [Hit(f"tid-{index}", artist, title)]
    for index, (artist, title) in enumerate(ROWS[:4], start=1)
}


@pytest.fixture
def account(installed, monkeypatch):
    """A catalogue that can search, and an account that records every call."""
    fake = FakeCatalogue(searches=dict(SEARCHES))
    monkeypatch.setattr(catalogue, "resolve", catalogue_factory(fake))
    held = outbound_fakes.StrictAccount()
    bind_account(monkeypatch, held)
    return installed, fake, held


def _listed(cfg, name: str, text: str) -> Path:
    folder = cfg.library.root.parent / "lists"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(text, encoding="utf-8")
    return folder / name


def _tracklist(cfg, rows=ROWS, name: str = f"{NAME}.txt") -> Path:
    return _listed(cfg, name, "".join(f"{a} - {t}\n" for a, t in rows))


def _two_acts(argv: list[str], gate: str, option: str = "apply") -> tuple[int, dict]:
    """R34's two acts on an explicit gate, then the run that carries them out."""
    refused = _asked(argv)
    assert refused["cause"]["detail"]["gate"] == gate
    run_id = refused["run_id"]
    code, decided = drive(["run", "decide", run_id, gate, option, "--actor", "a-person"])
    assert code == int(ExitCode.OK), decided
    return drive(["--run", run_id, *argv])


def _build(path: Path, option: str = "apply", *extra: str) -> tuple[int, dict]:
    return _two_acts(["export", "set", str(path), *extra], BUILD, option)


def _built(path: Path, option: str = "apply", *extra: str) -> dict:
    code, done = _build(path, option, *extra)
    assert code == int(ExitCode.OK), done
    return done


def _seventh(cfg, name: str) -> dict:
    """The one row of a tracklist of ``SEVEN``, planned and declined."""
    (row,) = _tracks(_built(_tracklist(cfg, rows=(SEVEN,), name=name), "abort"))
    return row


def _landed(cfg, name: str = "set-batch") -> Path:
    folder = cfg.library.root / "landed"
    folder.mkdir(parents=True, exist_ok=True)
    xml = folder / f"{name}_inboxed.xml"
    xml.write_bytes(b"<DJ_PLAYLISTS Version='1.0.0'></DJ_PLAYLISTS>\n")
    return xml


def _archive(xml: Path, option: str = "apply", name: str = NAME) -> tuple[int, dict]:
    return _two_acts(["export", "archive", name, "--xml", str(xml)], ARCHIVE, option)


def _archived(xml: Path, option: str = "apply", name: str = NAME) -> dict:
    code, done = _archive(xml, option, name)
    assert code == int(ExitCode.OK), done
    return done


@pytest.fixture
def built(account):
    """``account`` with the five row set built on it and approved."""
    _built(_tracklist(account[0]))
    return account


def _tracks(done: dict) -> list[dict]:
    return [item for item in done["data"]["items"] if item["kind"] == "track"]


def _accepted(cfg, line: str, hits, option: str) -> None:
    """A person accepts ``option`` in review for the tracklist row ``line``."""
    (wanted,) = match.read_text_lines(f"{line}\n")
    answer = candidates.read_answer(wanted, tuple(hits))
    with review.open_store(cfg) as items:
        offered = candidates.propose(items, wanted, answer, handler_key="intake.missing")
    argv = ["review", "resolve", offered.item_id, "--verdict", "accepted", "--option", option]
    code, resolved = drive(argv)
    assert code == int(ExitCode.OK), resolved


# 1. The declaration
def test_both_verbs_write_only_the_account_behind_an_explicit_gate():
    for name, gate in (("export.set", BUILD), ("export.archive", ARCHIVE)):
        entry = registry.entry(name)
        assert entry.writes == frozenset({"remote"}), name
        assert entry.module_id == "export" and entry.feature_rows == (36,)
        # The set's second gate is the rename's (U140), held in its own suite.
        spec = entry.gates[0]
        assert (spec.name, spec.options, spec.explicit) == (gate, ("apply", "abort"), True)
        assert spec.digest_source == "plan"
        assert [one.name for one in entry.gates[1:]] == (
            ["export.set.rename"] if name == "export.set" else []
        )
    assert registry.entry("export.archive").destructive
    # U1151: ``--prune`` takes tracks it added off the playlist it made.
    assert registry.entry("export.set").destructive


def test_a_tracklist_name_keeps_the_digest_that_tells_two_recordings_apart():
    # Two recordings sharing a stem are two sets, each keyed by its name.
    named = {
        "REC001-aaaaaaaaaaaa.tracklist.txt": "REC001-aaaaaaaaaaaa",
        "REC001-bbbbbbbbbbbb.tracklist.txt": "REC001-bbbbbbbbbbbb",
        "typed set.txt": "typed set", "found.list.json": "found",
    }
    assert {name: set_cli.name_of(Path(name)) for name in named} == named
    assert set_cli.set_name(" Live / Boiler Room ") == "Live - Boiler Room"


# 2. The set playlist
def test_five_rows_with_one_unmatched_plan_four_and_name_the_fifth(account):
    cfg, _fake, held = account
    done = _built(_tracklist(cfg), "abort")
    assert done["outcome"] == "no_op" and held.created == [] and held.added == []
    rows = _tracks(done)
    assert [row["action"] for row in rows] == ["add"] * 4 + ["unmatched"]
    fifth = rows[4]
    assert (fifth["artist"], fifth["title"]) == ("Artist Five", "Title Five")
    assert fifth["why"] == "the provider's search returned nothing for it"
    assert done["data"]["totals"]["add"] == 4 and done["data"]["totals"]["unmatched"] == 1
    (warning,) = [w for w in done["warnings"] if w["code"] == "export-tracks-unmatched"]
    assert "Artist Five - Title Five: the provider's search returned nothing" in warning["message"]


def test_approved_the_account_holds_a_private_playlist_of_four_in_order(account):
    cfg, _fake, held = account
    done = _built(_tracklist(cfg))
    assert done["outcome"] == "ok"
    assert held.created == [NAME]
    (playlist,) = held.playlists
    assert playlist in held.private
    assert held.playlists[playlist] == ["tid-1", "tid-2", "tid-3", "tid-4"]
    recorded = ledger.set_playlist(cfg, NAME)
    assert recorded is not None and recorded.remote_id == playlist
    assert recorded.added == frozenset({"tid-1", "tid-2", "tid-3", "tid-4"})
    # The answer names the fifth on the run that wrote, too (R-850).
    assert any(w["code"] == "export-tracks-unmatched" for w in done["warnings"])


def test_a_second_run_onto_the_same_set_plans_nothing(account):
    cfg, _fake, held = account
    path = _tracklist(cfg)
    _built(path)
    held.chunks.clear()
    done = _built(path)
    assert done["outcome"] == "no_op"
    assert done["data"]["totals"]["writes"] is False
    assert held.created == [NAME] and held.chunks == []
    assert [row["action"] for row in _tracks(done)] == ["already"] * 4 + ["unmatched"]


def test_a_row_added_to_the_tracklist_later_is_added_to_the_same_playlist(built):
    cfg, fake, held = built
    fake.searches[FIVE] = [Hit("tid-5", *FIVE)]
    _built(_tracklist(cfg))
    assert held.created == [NAME]
    (playlist,) = held.playlists
    assert held.playlists[playlist][-1] == "tid-5"


def test_a_set_with_nothing_matched_makes_no_empty_playlist(account):
    cfg, _fake, held = account
    done = _built(_tracklist(cfg, rows=(("Nobody", "Nothing"),), name="empty.txt"))
    assert done["outcome"] == "no_op" and held.created == []
    assert ledger.set_playlist(cfg, "empty") is None


def test_a_search_the_provider_cannot_answer_refuses_before_the_gate(installed, monkeypatch):
    monkeypatch.setattr(catalogue, "resolve", catalogue_factory(UnreadableCatalogue()))
    held = outbound_fakes.StrictAccount()
    bind_account(monkeypatch, held)
    code, refused = drive(["export", "set", str(_tracklist(installed))])
    assert code != int(ExitCode.DECISION_REQUIRED), refused
    assert refused["cause"]["reason"] == "unavailable-transient"
    assert held.created == []


def test_two_exact_candidates_are_not_chosen_between(account):
    cfg, fake, held = account
    fake.searches[FIVE] = [Hit("tid-5a", *FIVE), Hit("tid-5b", *FIVE)]
    done = _built(_tracklist(cfg), "abort")
    fifth = _tracks(done)[4]
    assert fifth["action"] == "unmatched" and "several match it exactly" in fifth["why"]


def test_the_sweep_never_reads_a_set_playlist_as_intake(account, monkeypatch):
    from cratekit.sync import cli as sync_cli
    cfg, _fake, _held = account
    _built(_tracklist(cfg))
    built = ledger.set_playlist_ids(cfg)
    assert len(built) == 1
    (playlist_id,) = built
    listed = AccountPlaylist(playlist_id=playlist_id, name=NAME, tracks=4)
    excluded = sync_playlists.exclusion(listed, recorded=set(), in_flight=set(), set_built=built)
    assert excluded is sync_playlists.Excluded.SET_PLAYLIST
    handed: list[frozenset[str]] = []
    class Stop(Exception):
        pass
    def plan(store, cfg_, found, *, handler_key, label_built=frozenset(), set_built=frozenset(),
             paired=frozenset(), released=frozenset(), mirrored=frozenset()):
        handed.append(set_built)
        raise Stop
    monkeypatch.setattr(sync_playlists, "plan", plan)
    with pytest.raises(Stop):
        sync_cli._plan_playlists(SimpleNamespace(handler_key="intake.playlist"), None)
    assert handed == [built]


def _document(cfg, name: str, origin: str, rows: list[dict]) -> Path:
    return _listed(cfg, name, json.dumps({"list": 1, "origin": origin, "tracks": rows}))


def test_a_tidal_list_documents_own_identifiers_are_used_without_a_search(account):
    cfg, fake, held = account
    rows = [{"id": "tid-9", "title": "Title Nine", "artist": {"name": "Artist Nine"}}]
    _built(_document(cfg, "doc.list.json", "tidal", rows))
    assert fake.searched_for == []
    (playlist,) = held.playlists
    assert held.playlists[playlist] == ["tid-9"]


def test_another_sources_identifier_is_never_handed_to_the_account(account):
    cfg, fake, held = account
    rows = [{"id": "sp-1", "name": "Title One", "artists": [{"name": "Artist One"}]}]
    done = _built(_document(cfg, "spot.list.json", "spotify", rows), "abort")
    (row,) = _tracks(done)
    assert row["id"] != "sp-1"
    assert fake.searched_for, "the row was searched for rather than read off its source id"


def test_a_track_refused_before_is_said_as_refused_not_as_on_the_playlist(account):
    cfg, _fake, held = account
    held.unaddable.add("tid-2")
    done = _built(_tracklist(cfg))
    assert any(w["code"] == "export-set-tracks-refused" for w in done["warnings"])
    done = _built(_tracklist(cfg))
    actions = [row["action"] for row in _tracks(done)]
    assert actions == ["already", "refused", "already", "already", "unmatched"]
    assert "would not add it" in _tracks(done)[1]["why"]


def test_a_track_taken_off_by_a_person_is_said_and_not_put_back(built):
    cfg, _fake, held = built
    (playlist,) = held.playlists
    held.playlists[playlist].remove("tid-3")
    fake_rows = (*ROWS, ("Artist One", "Title One"))
    done = _built(_tracklist(cfg, rows=fake_rows))
    actions = [row["action"] for row in _tracks(done)]
    assert actions == ["already", "already", "taken-off", "already", "unmatched", "repeat"]
    assert "tid-3" not in held.playlists[playlist]


def test_a_track_already_on_the_playlist_and_never_recorded_is_not_asked_for(built):
    cfg, fake, held = built
    (playlist,) = held.playlists
    # The fifth row's track was added by hand: on the playlist, never written here.
    held.playlists[playlist].append("tid-5")
    fake.searches[FIVE] = [Hit("tid-5", *FIVE)]
    held.chunks.clear()
    done = _built(_tracklist(cfg))
    assert done["outcome"] == "no_op" and held.chunks == []
    assert _tracks(done)[4]["action"] == "already"


def test_a_row_carrying_an_isrc_is_matched_through_the_accounts_own_match(account):
    cfg, fake, held = account
    held.catalog["set-row-1"] = "tid-by-isrc"
    rows = [{"title": "Title Six", "artist": {"name": "Artist Six"}, "isrc": "QZABC2600001"}]
    done = _built(_document(cfg, "isrc.list.json", "tidal", rows))
    (row,) = _tracks(done)
    assert (row["id"], row["how"]) == ("tid-by-isrc", "isrc")
    assert held.matches[0]["isrc"] == "QZABC2600001" and fake.searched_for == []


def test_a_candidate_accepted_in_review_is_used_and_not_searched_for_again(account):
    cfg, fake, _held = account
    fake.searches[FIVE] = [Hit("tid-5a", *FIVE), Hit("tid-5b", *FIVE)]
    _accepted(cfg, "Artist Five - Title Five", fake.searches[FIVE], "tid-5b")
    fake.searched_for.clear()
    done = _built(_tracklist(cfg), "abort")
    fifth = _tracks(done)[4]
    assert (fifth["id"], fifth["how"], fifth["action"]) == ("tid-5b", "accepted", "add")
    assert FIVE not in fake.searched_for


# 2b. R-879: a set the library holds, and a search that fills its page
SEVEN = ("Artist Seven", "Title Seven")


@pytest.fixture(scope="module")
def silence(tmp_path_factory) -> Path:
    """One real FLAC, encoded once and copied per file, because ffmpeg is slow."""
    return synth_container(tmp_path_factory.mktemp("synth"), ".flac")


def _tagged(silence: Path, target: Path, **fields: str) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(silence, target)
    assert tags.write_tags(target, fields)
    return target


def _held(silence, cfg, isrc: str = "", name: str = "Title Seven", album: str = "") -> Path:
    """A real file the library holds for ``SEVEN``, carrying ``isrc`` and ``album`` when given."""
    fields = {"artist": SEVEN[0], "title": f"04A - 126 - {name}", "isrc": isrc, "album": album}
    target = cfg.library.root / cfg.library.music_dir / f"04A - 126 - {SEVEN[0]} - {name}.flac"
    return _tagged(silence, target, **{key: value for key, value in fields.items() if value})


def _isrc_asked(album: str = "") -> dict:
    """What the account is asked for ``SEVEN`` by its held file's ISRC."""
    return {"identity": "set-row-1", "isrc": "QZABC2600007", "title": SEVEN[1], "artist": SEVEN[0],
            "album": album}


def _paged(account, hits: list) -> tuple[dict, FakeCatalogue]:
    """``SEVEN``'s row planned over a search serving ``hits``, and the catalogue that served it."""
    cfg, fake, _held = account
    fake.searches[SEVEN] = hits
    return _seventh(cfg, "paged.txt"), fake


def _filler(count: int, start: int = 0) -> list[Hit]:
    """Hits that resemble nothing the row says, to fill a page."""
    return [Hit(f"fill-{n}", "Other Act", f"Unrelated {n}") for n in range(start, start + count)]


@pytest.mark.parametrize(
    ("album", "handed", "listed"),
    # R-572: the set path reads the album beside the ISRC the way file_identity does.
    [("", "", "held.txt"), ("  Tidal Lines ", "Tidal Lines", "held-album.txt")],
    ids=["no-album-tag", "its-album-tag-handed-over"])
def test_a_row_the_library_holds_is_listed_by_its_files_isrc_with_no_search(
    account, silence, album, handed, listed):
    cfg, fake, held = account
    _held(silence, cfg, isrc="QZABC2600007", album=album)
    held.catalog["set-row-1"] = "tid-by-file"
    row = _seventh(cfg, listed)
    assert (row["id"], row["how"], row["action"]) == ("tid-by-file", "library-isrc", "add")
    # Once, at the gate's refusal: the run that carries it out reads the frozen row (R-2634).
    assert held.matches == [_isrc_asked(album=handed)]
    assert held.agreeing == ["set-row-1"], "a file's tag was trusted alone"
    assert fake.searched_for == []


def test_a_persons_answer_in_review_wins_over_the_librarys_file(account, silence):
    cfg, fake, held = account
    _held(silence, cfg, isrc="QZABC2600007")
    held.catalog["set-row-1"] = "tid-by-file"
    fake.searches[SEVEN] = [Hit("tid-7a", *SEVEN), Hit("tid-7b", *SEVEN)]
    _accepted(cfg, "Artist Seven - Title Seven", fake.searches[SEVEN], "tid-7b")
    row = _seventh(cfg, "held.txt")
    assert (row["id"], row["how"]) == ("tid-7b", "accepted")
    assert held.matches == []


def test_a_held_file_whose_isrc_the_account_cannot_name_is_searched_and_said(account, silence):
    cfg, fake, held = account
    _held(silence, cfg, isrc="QZABC2600007")
    row = _seventh(cfg, "held.txt")
    assert row["action"] == "unmatched"
    assert row["why"].startswith(
        "the provider names no single track under its library file's ISRC QZABC2600007; ")
    assert fake.searched_for == [SEVEN]


def test_held_copies_carrying_different_isrcs_ask_the_account_nothing(account, silence):
    cfg, fake, held = account
    _held(silence, cfg, isrc="QZABC2600007")
    music = cfg.library.root / cfg.library.music_dir
    copy = music / "copy" / f"04A - 126 - {SEVEN[0]} - {SEVEN[1]}.flac"
    _tagged(silence, copy, artist=SEVEN[0], title=f"04A - 126 - {SEVEN[1]}", isrc="QZABC2600009")
    row = _seventh(cfg, "held.txt")
    assert held.matches == []
    assert row["why"].startswith(
        "the library holds it in 2 file(s) carrying 2 different ISRCs, so none was asked about; ")


def test_another_versions_isrc_is_not_the_rows(account, silence):
    cfg, _fake, held = account
    _held(silence, cfg, isrc="QZABC2600007")
    _held(silence, cfg, isrc="QZABC2600010", name="Title Seven (Extended Mix)")
    held.catalog["set-row-1"] = "tid-by-file"
    row = _seventh(cfg, "held.txt")
    assert (row["id"], row["how"]) == ("tid-by-file", "library-isrc")
    assert {one["isrc"] for one in held.matches} == {"QZABC2600007"}


@pytest.mark.parametrize(
    "isrc, name",
    [("QZABC2600010", "Title Seven (Extended Mix)"), ("QZABC2600008", "Another Title")],
    ids=["held-only-at-another-version", "not-held"])
def test_a_row_the_library_does_not_hold_asks_the_account_nothing(account, silence, isrc, name):
    """A file of another version, or another title, is not the row's."""
    cfg, _fake, held = account
    _held(silence, cfg, isrc=isrc, name=name)
    row = _seventh(cfg, "held.txt")
    assert held.matches == []
    assert row["why"] == "the provider's search returned nothing for it"


def test_a_held_file_with_no_isrc_is_searched_and_says_so(account, silence):
    cfg, fake, held = account
    _held(silence, cfg)
    row = _seventh(cfg, "held.txt")
    assert row["why"].startswith("the library holds it and its file carries no ISRC; ")
    assert held.matches == [] and fake.searched_for == [SEVEN]


def test_an_absent_music_folder_is_said_and_never_read_as_holding_nothing(account):
    cfg, _fake, held = account
    (cfg.library.root / cfg.library.music_dir).rmdir()
    row = _seventh(cfg, "held.txt")
    assert "music folder" in row["why"] and "is not there" in row["why"]
    assert held.matches == []


def test_a_full_first_page_with_one_exact_and_a_second_with_none_lists_it(account):
    row, fake = _paged(account, [Hit("tid-7", *SEVEN), *_filler(49), *_filler(10, start=49)])
    assert (row["id"], row["how"], row["action"]) == ("tid-7", "search", "add")
    assert fake.pages_asked == [(*SEVEN, 0), (*SEVEN, catalogue.TRACK_SEARCH_PAGE)]


@pytest.mark.parametrize(
    "hits",
    [[*_filler(50), Hit("tid-7", *SEVEN)],
     [Hit("tid-7", *SEVEN), *_filler(49), Hit("tid-7", *SEVEN)]],
    ids=["on-the-second-page-alone", "served-again-on-the-next-page"])
def test_one_exact_track_over_two_pages_is_listed(account, hits):
    row, _fake = _paged(account, hits)
    assert (row["id"], row["how"]) == ("tid-7", "search")


def test_a_second_distinct_exact_match_on_the_next_page_leaves_it_out_as_several(account):
    row, _fake = _paged(account, [Hit("tid-7a", *SEVEN), *_filler(49), Hit("tid-7b", *SEVEN)])
    assert row["action"] == "unmatched"
    assert "several match it exactly, 2 distinct tracks" in row["why"]


def test_no_exact_match_on_any_page_leaves_it_out_as_none(account):
    near = Hit("tid-near", SEVEN[0], "Title Sevens")
    row, _fake = _paged(account, [*_filler(50), *_filler(5, start=50), near])
    assert row["action"] == "unmatched"
    assert row["why"].startswith(
        "the provider's search returned 56 hit(s) over 2 page(s) and none matches it exactly")


def test_the_page_bound_reached_leaves_it_out_and_says_so(account):
    pages, page = candidates.SEARCH_PAGES, catalogue.TRACK_SEARCH_PAGE
    row, fake = _paged(account, [Hit("tid-7", *SEVEN), *_filler(pages * page + 20 - 1)])
    assert row["action"] == "unmatched"
    assert "the page bound was reached with one exact match" in row["why"]
    assert [offset for *_row, offset in fake.pages_asked] == [n * page for n in range(pages)]


def test_the_walk_never_asks_past_the_providers_ceiling_of_300():
    """Past the client's documented 300 rows a page comes back empty, read as the end."""
    hits = [Hit("tid-7", *SEVEN), *_filler(399)]
    answer, asked = _walk("Artist Seven - Title Seven", hits)
    assert max(asked) + catalogue.TRACK_SEARCH_PAGE <= 300
    assert answer.full and candidates.sole_exact(answer) is None


def test_a_title_read_two_ways_on_a_full_page_says_so_and_not_the_bound(account):
    cfg, fake, _held_account = account
    row = ("Artist Seven", "Sun Path - Live")
    (wanted,) = match.read_text_lines("Artist Seven - Sun Path - Live\n")
    assert wanted.other_reading is not None, "the fixture's title no longer reads two ways"
    fake.searches[(wanted.artist, candidates.query_title(wanted))] = _filler(60)
    done = _built(_tracklist(cfg, rows=(row,), name="paged.txt"), "abort")
    (said,) = _tracks(done)
    assert "its title reads two ways" in said["why"], said["why"]
    assert "page bound" not in said["why"]


def test_an_exact_match_with_no_identifier_is_not_said_to_resemble_nothing(account):
    row, _fake = _paged(account, [Hit("", *SEVEN)])
    assert "carries no identifier" in row["why"]
    assert "none resembles it" not in row["why"]


# U1163: a song the provider lists under several releases, or one exact match at the page bound.
def _release(
    hit: Hit, *, isrc: str = "", duration: float | None = None, released: str = "",
    artists: tuple[str, ...] = (),
) -> Hit:
    """``hit`` carrying what a provider row says of its release."""
    hit.isrc = isrc
    if duration is not None:
        hit.duration = duration
    if released:
        hit.release_date = released
    if artists:
        hit.artists = [{"name": name} for name in artists]
    return hit


def _chosen(account, hits: list) -> tuple[dict, dict]:
    """``SEVEN``'s row planned over ``hits`` and declined, and what its gate showed.

    The row is read from the continue, so what it says came through the frozen record.
    """
    cfg, fake, _held = account
    fake.searches[SEVEN] = hits
    argv = ["export", "set", str(_tracklist(cfg, rows=(SEVEN,), name="releases.txt"))]
    refused = _asked(argv)
    code, done = _continue(refused, argv, "abort")
    assert code == int(ExitCode.OK), done
    (row,) = _tracks(done)
    return row, refused["cause"]["detail"]["shown"]


ONE_ISRC = "QZABC2600071"


@pytest.mark.parametrize(
    ("hits", "taken"),
    [
        ([_release(Hit("200", *SEVEN), isrc=ONE_ISRC, released="2012-03-01"),
          _release(Hit("100", *SEVEN), isrc="QZ-ABC-26-00071", released="2009-06-01")], "100"),
        ([_release(Hit("100", *SEVEN), isrc=ONE_ISRC, released="2014-01-01"),
          _release(Hit("200", *SEVEN), isrc=ONE_ISRC, released="2009-06-01")], "200"),
        ([_release(Hit("100", *SEVEN), isrc=ONE_ISRC), _release(Hit("99", *SEVEN), isrc=ONE_ISRC)],
         "99"),
        ([_release(Hit("100", *SEVEN), isrc=ONE_ISRC),
          _release(Hit("300", *SEVEN), isrc=ONE_ISRC, released="2020-01-01")], "300"),
    ],
    ids=["earliest-first-served-last", "earliest-served-last", "lowest-id-numerically",
         "a-dated-release-before-an-undated-one"])
def test_releases_sharing_an_isrc_are_one_recording_and_take_the_earliest(account, hits, taken):
    row, shown = _chosen(account, hits)
    assert (row["id"], row["how"], row["action"]) == (taken, "same-recording", "add")
    assert row["chosen"] == (
        f"chosen from 2 releases of one recording, all under the ISRC {ONE_ISRC}: the "
        f"earliest release, then the lowest provider id")
    assert shown["how chosen"] == [f"{SEVEN[0]} - {SEVEN[1]}: {row['chosen']}"]


@pytest.mark.parametrize(
    ("apart", "one"),
    [(0, True), (2, True), (2.5, False), (30, False)],
    ids=["same-length", "two-seconds-apart", "past-two-seconds", "thirty-seconds-apart"])
def test_releases_with_no_isrc_are_one_recording_only_within_two_seconds(account, apart, one):
    hits = [_release(Hit("tid-b", *SEVEN), duration=300 + apart, released="2015-01-01"),
            _release(Hit("tid-a", *SEVEN), duration=300, released="2011-01-01")]
    row, _shown = _chosen(account, hits)
    if one:
        assert (row["id"], row["how"]) == ("tid-a", "same-recording")
        assert "with the same artists, title and version and lengths within 2 seconds" in (
            row["chosen"])
    else:
        assert row["action"] == "unmatched" and "chosen" not in row
        assert "several match it exactly, 2 distinct tracks" in row["why"]
        assert "how chosen" not in _shown


@pytest.mark.parametrize(
    "hits",
    [
        [_release(Hit("tid-a", *SEVEN), isrc=ONE_ISRC, duration=300),
         _release(Hit("tid-b", *SEVEN), isrc="QZABC2600072", duration=300)],
        [_release(Hit("tid-a", *SEVEN), isrc=ONE_ISRC, duration=300),
         _release(Hit("tid-b", *SEVEN), isrc=ONE_ISRC, duration=330)],
        [_release(Hit("tid-a", *SEVEN), duration=300), _release(Hit("tid-b", *SEVEN))],
        [_release(Hit("tid-a", *SEVEN), duration=300, artists=("Artist Seven",)),
         _release(Hit("tid-b", *SEVEN), duration=300, artists=("Artist Seven", "Guest Act"))],
        [_release(Hit("tid-a", *SEVEN), isrc=ONE_ISRC, duration=300), _release(Hit("tid-b", *SEVEN))],
        [_release(Hit("tid-a", *SEVEN), isrc=ONE_ISRC, duration=300, artists=("Artist Seven",)),
         _release(Hit("tid-b", *SEVEN), duration=300, artists=("Artist Seven", "Guest Act"))],
    ],
    ids=["two-isrcs", "one-isrc-thirty-seconds-apart", "a-length-unknown", "other-artists",
         "one-carries-the-isrc-the-other-nothing", "one-carries-the-isrc-the-other-a-guest"])
def test_releases_that_may_be_two_recordings_still_refuse(account, hits):
    row, _shown = _chosen(account, hits)
    assert row["action"] == "unmatched"
    assert "several match it exactly, 2 distinct tracks, so none was chosen" in row["why"]


def test_a_version_word_still_separates_releases_under_one_isrc(account):
    """One ISRC can carry the radio edit too, which is not the row's version."""
    hits = [_release(Hit("tid-a", *SEVEN), isrc=ONE_ISRC, released="2011-01-01"),
            _release(Hit("tid-edit", *SEVEN, version="Radio Edit"), isrc=ONE_ISRC,
                     released="2001-01-01"),
            _release(Hit("tid-b", *SEVEN), isrc=ONE_ISRC, released="2016-01-01")]
    row, _shown = _chosen(account, hits)
    assert (row["id"], row["how"]) == ("tid-a", "same-recording")
    assert row["chosen"].startswith("chosen from 2 releases of one recording")


def test_releases_of_one_recording_read_on_past_a_full_page_and_a_second_recording_refuses(
        account):
    one = [_release(Hit("tid-a", *SEVEN), isrc=ONE_ISRC), _release(Hit("tid-b", *SEVEN), isrc=ONE_ISRC)]
    row, fake = _paged(account, [*one, *_filler(48), *_filler(3, start=48)])
    assert (row["id"], row["how"]) == ("tid-a", "same-recording")
    assert len(fake.pages_asked) == 2, "one recording on a full page was read as settled"
    other = _release(Hit("tid-c", *SEVEN), isrc="QZABC2600072")
    row, _fake = _paged(account, [*one, *_filler(48), other])
    assert row["action"] == "unmatched" and "3 distinct tracks" in row["why"]


def _bound(account, hit: Hit) -> tuple[dict, FakeCatalogue]:
    """``SEVEN``'s row whose search fills its page bound with ``hit`` its one exact match."""
    pages, page = candidates.SEARCH_PAGES, catalogue.TRACK_SEARCH_PAGE
    return _paged(account, [hit, *_filler(pages * page + 20 - 1)])


def test_one_exact_match_at_the_bound_is_taken_when_its_isrc_names_it_alone(account):
    _cfg, _fake, held = account
    held.catalog["set-row-1"] = "tid-7"
    row, fake = _bound(account, _release(Hit("tid-7", *SEVEN), isrc=ONE_ISRC))
    assert (row["id"], row["how"], row["action"]) == ("tid-7", "narrowed", "add")
    assert row["chosen"] == (
        f"the one exact match when the search reached its page bound, taken because the "
        f"provider's ISRC lookup of {ONE_ISRC} names it alone among the releases agreeing "
        f"with the row")
    assert held.matches == [{"identity": "set-row-1", "isrc": ONE_ISRC, "title": SEVEN[1],
                             "artist": SEVEN[0], "album": ""}]
    assert held.agreeing == ["set-row-1"], "the lookup was not held to the row's version"
    assert len(fake.pages_asked) == candidates.SEARCH_PAGES


@pytest.mark.parametrize(
    ("named", "reason", "said"),
    [("tid-other", "", "names another track, tid-other, so it was not taken"),
     ("", "the ISRC names 2 provider tracks", "did not name it alone (the ISRC names 2 provider"),
     ("", "", f"did not name it alone (the provider names no single track under its one "
              f"exact match's ISRC {ONE_ISRC})")],
    ids=["names-another", "names-two", "names-nothing"])
def test_one_exact_match_at_the_bound_whose_isrc_names_another_refuses(
        account, named, reason, said):
    _cfg, _fake, held = account
    if named:
        held.catalog["set-row-1"] = named
    held.reasons["set-row-1"] = reason
    row, _fake = _bound(account, _release(Hit("tid-7", *SEVEN), isrc=ONE_ISRC))
    assert row["action"] == "unmatched"
    assert "the page bound was reached with one exact match that may not be the only one" in (
        row["why"])
    assert f"the provider's ISRC lookup of {ONE_ISRC} {said}" in row["why"]


def test_a_lookup_that_fails_at_the_bound_leaves_the_row_out(account, monkeypatch):
    _cfg, _fake, held = account

    def broken(**_asked):
        raise RuntimeError("the provider timed out")

    monkeypatch.setattr(held, "match_track", broken)
    row, _fake = _bound(account, _release(Hit("tid-7", *SEVEN), isrc=ONE_ISRC))
    assert row["action"] == "unmatched"
    assert f"the provider's ISRC lookup of {ONE_ISRC} failed (the provider timed out)" in (
        row["why"])


def test_a_refusal_the_account_raises_at_the_bound_refuses_the_run_whole(account, monkeypatch):
    cfg, fake, held = account

    def parked(**_asked):
        raise refuse("unavailable-transient", "the provider asked for a pause", origin=("test",))

    monkeypatch.setattr(held, "match_track", parked)
    pages, page = candidates.SEARCH_PAGES, catalogue.TRACK_SEARCH_PAGE
    fake.searches[SEVEN] = [_release(Hit("tid-7", *SEVEN), isrc=ONE_ISRC),
                            *_filler(pages * page + 20 - 1)]
    code, said = drive(["export", "set", str(_tracklist(cfg, rows=(SEVEN,), name="parked.txt"))])
    assert code != int(ExitCode.OK)
    assert said["cause"]["reason"] == "unavailable-transient", said
    assert held.created == []


def test_one_exact_match_at_the_bound_with_no_isrc_asks_nothing(account):
    _cfg, _fake, held = account
    held.catalog["set-row-1"] = "tid-7"
    row, _fake = _bound(account, Hit("tid-7", *SEVEN))
    assert row["action"] == "unmatched"
    assert "its one exact match carries no ISRC to narrow the search by" in row["why"]
    assert held.matches == []


def test_releases_of_one_recording_at_the_bound_ask_nothing_and_say_so(account):
    _cfg, _fake, held = account
    one = [_release(Hit("tid-a", *SEVEN), isrc=ONE_ISRC), _release(Hit("tid-b", *SEVEN), isrc=ONE_ISRC)]
    pages, page = candidates.SEARCH_PAGES, catalogue.TRACK_SEARCH_PAGE
    row, _fake = _paged(account, [*one, *_filler(pages * page + 20 - 2)])
    assert row["action"] == "unmatched"
    assert "the page bound was reached with 2 releases of one recording" in row["why"]
    assert held.matches == []


def test_a_rerun_adds_nothing_twice_even_when_an_earlier_release_appears(account):
    cfg, fake, held = account
    rows = (SEVEN,)
    fake.searches[SEVEN] = [_release(Hit("200", *SEVEN), isrc=ONE_ISRC, released="2012-01-01"),
                            _release(Hit("300", *SEVEN), isrc=ONE_ISRC, released="2014-01-01")]
    path = _tracklist(cfg, rows=rows, name="releases.txt")
    (first,) = _tracks(_built(path))
    assert (first["id"], first["action"]) == ("200", "add")
    (again,) = _tracks(_built(path, "abort"))
    assert (again["id"], again["action"]) == ("200", "already")
    fake.searches[SEVEN].append(_release(Hit("100", *SEVEN), isrc=ONE_ISRC, released="2001-01-01"))
    done = _built(path, "abort")
    (later,) = _tracks(done)
    assert (later["id"], later["action"]) == ("200", "already")
    assert "the release this set already added" in later["chosen"]
    assert done["data"]["totals"]["add"] == 0


def test_what_a_provider_row_says_of_its_release_is_read_and_never_guessed():
    from datetime import date, datetime

    (wanted,) = match.read_text_lines(f"{SEVEN[0]} - {SEVEN[1]}\n")
    dated = _release(Hit("1", *SEVEN), isrc="qz-abc-26-00071", duration=301.5,
                     artists=("Artist Seven", "Guest Act"))
    dated.album = {"name": "An Album", "releaseDate": "2009-06-01T00:00:00"}
    dated.tidal_release_date = datetime(2015, 1, 1)
    listed = _release(Hit("2", *SEVEN), duration=True)
    listed.tidal_release_date = date(2015, 1, 1)
    yearly = _release(Hit("3", *SEVEN), duration=0, released="2009")
    one, two, three = candidates.read_answer(wanted, (dated, listed, yearly)).candidates
    assert (one.isrc, one.length, one.released) == (ONE_ISRC, 301.5, "2009-06-01")
    assert one.artists == {"artist seven", "guest act"}
    assert (two.isrc, two.length, two.released) == ("", None, "2015-01-01")
    assert two.artists == {"artist seven"}, "a row billing no list is its own artist"
    assert (three.length, three.released) == (None, ""), "a year alone was read as a day"


def test_a_chosen_row_round_trips_through_the_frozen_record():
    rows = (sets.SetRow(1, "A", "One", "t-1", "same-recording", chosen="chosen from 2"),)
    held = {"N": set_frozen.Held(rows, "2026", "f1")}
    raw = json.loads(json.dumps(set_frozen.freeze(held, {}, {})))
    again = set_frozen.thawed(raw)
    assert again is not None and again.sets == held
    del raw["sets"]["N"]["rows"][0]["chosen"]
    assert set_frozen.thawed(raw) is None, "a row of the old shape was trusted"


def test_intake_missing_lists_one_recording_under_several_releases(account):
    (wanted,) = match.read_text_lines(f"{SEVEN[0]} - {SEVEN[1]}\n")
    hits = (_release(Hit("200", *SEVEN), isrc=ONE_ISRC, released="2012-01-01"),
            _release(Hit("100", *SEVEN), isrc=ONE_ISRC, released="2009-01-01"))
    with review.open_store(account[0]) as items:
        said = candidates.propose(
            items, wanted, candidates.read_answer(wanted, hits), handler_key="intake.missing")
    assert (said.state, said.track.ref) == (candidates.LISTED, "100")
    assert said.reason.startswith(
        "the provider's search holds 2 releases of one recording matching it, and the "
        "earliest was taken, ")


def _walk(line: str, hits: list) -> tuple[candidates.Answer, list[int]]:
    """``search_pages`` over ``hits`` served a page at a time, and the offsets asked."""
    (wanted,) = match.read_text_lines(f"{line}\n")
    asked: list[int] = []
    def search(offset: int):
        asked.append(offset)
        return hits[offset : offset + catalogue.TRACK_SEARCH_PAGE]
    return candidates.search_pages(search, wanted), asked


def test_a_short_first_page_is_read_once():
    answer, asked = _walk("Artist Seven - Title Seven", [Hit("tid-7", *SEVEN)])
    assert asked == [0] and answer.pages == 1 and not answer.full
    assert candidates.sole_exact(answer).track.ref == "tid-7"


class _Unreadable:
    id = "tid-x"


@pytest.mark.parametrize(
    ("line", "hits", "said"),
    [
        ("Artist Seven - Title Seven", [Hit("tid-7a", *SEVEN), Hit("tid-7b", *SEVEN)], None),
        ("Artist Seven - Sun Path - Live",
         [Hit("tid-7", "Artist Seven", "Sun Path", version="Live")], lambda read: read.ambiguous),
        ("Artist Seven - Title Seven", [Hit("tid-7", *SEVEN), _Unreadable()],
         lambda answer: answer.unreadable == 1),
        ("Artist Seven - Title Seven", [Hit("", *SEVEN)], None),
    ],
    ids=["two-exact-matches", "a-title-that-reads-two-ways", "an-unreadable-row",
         "an-exact-match-with-no-identifier"])
def test_a_full_first_page_that_can_list_nothing_reads_no_second_page(line, hits, said):
    answer, asked = _walk(line, [*hits, *_filler(60)])
    if said is not None:
        assert said(answer), "the fixture no longer reads as its case says"
    assert asked == [0] and candidates.sole_exact(answer) is None


def test_an_empty_page_after_full_ones_ends_the_listing_and_a_full_last_page_never_lists():
    hits = [Hit("tid-7", *SEVEN), *_filler(2 * catalogue.TRACK_SEARCH_PAGE - 1)]
    answer, asked = _walk("Artist Seven - Title Seven", hits)
    assert asked == [0, 50, 100], "the third page, empty, is the end of the listing"
    assert candidates.sole_exact(answer).track.ref == "tid-7"
    (wanted,) = match.read_text_lines("Artist Seven - Title Seven\n")
    two = candidates.read_pages(wanted, [tuple(hits[:50]), tuple(hits[50:100])])
    assert two.hits == 100 and two.full and candidates.sole_exact(two) is None


# 3. The archive
def test_the_archive_takes_records_and_files_it_in_a_year_folder_made_once(built):
    cfg, _fake, held = built
    other = "Second Night"
    _built(_tracklist(cfg, name=f"{other}.txt"))
    year = ledger.set_playlist(cfg, NAME).year
    xml = _landed(cfg)
    done = _archived(xml)
    assert done["outcome"] == "ok"
    first = ledger.set_playlist(cfg, NAME).remote_id
    # U142: the set's folder is Downloaded Sets <year>, never the plain year.
    assert held.folders_created == [f"Downloaded Sets {year}"]
    (folder_item,) = [item for item in done["data"]["items"] if item["kind"] == "folder"]
    assert folder_item["name"] == f"Downloaded Sets {year}"
    (folder_id,) = held.folder_names
    assert held.placed[first] == folder_id
    # U242: NO TITLE CHANGES, the set is held as taken under the pass.
    assert held.titles[first] == NAME and held.renamed == []
    taken = mark_record.MarkRecord(cfg).taken()
    assert [(t.playlist_id, t.name, t.by, t.how) for t in taken.values()] == [
        (first, NAME, "set-batch", mark_record.BY_SET)
    ]
    done = _archived(xml, name=other)
    second = ledger.set_playlist(cfg, other).remote_id
    assert held.folders_created == [f"Downloaded Sets {year}"]
    assert held.placed[second] == folder_id


def test_a_playlist_already_in_its_folder_is_left(built):
    cfg, _fake, held = built
    xml = _landed(cfg)
    _archived(xml)
    held.moves.clear()
    held.renamed.clear()
    done = _archived(xml)
    assert done["outcome"] == "no_op"
    assert held.moves == [] and held.renamed == [] and len(held.folders_created) == 1


def test_a_year_folder_deleted_on_the_account_is_made_again(built):
    cfg, _fake, held = built
    _built(_tracklist(cfg, name="Second Night.txt"))
    xml = _landed(cfg)
    _archived(xml)
    (gone,) = held.folder_names
    del held.folder_names[gone]
    _archived(xml, name="Second Night")
    assert len(held.folders_created) == 2
    (fresh,) = held.folder_names
    assert fresh != gone
    assert held.placed[ledger.set_playlist(cfg, "Second Night").remote_id] == fresh
    year = ledger.set_playlist(cfg, "Second Night").year
    assert ledger.set_folder(cfg, f"Downloaded Sets {year}") == fresh
    assert ledger.set_folder(cfg, year) == ""


def test_a_folder_named_as_the_year_by_hand_is_adopted_not_doubled(built):
    cfg, _fake, held = built
    year = ledger.set_playlist(cfg, NAME).year
    held.folder_names["by-hand"] = f"Downloaded Sets {year}"
    _archived(_landed(cfg))
    assert held.folders_created == []
    assert held.placed[ledger.set_playlist(cfg, NAME).remote_id] == "by-hand"


def test_a_set_put_in_its_folder_by_hand_writes_nothing_and_its_gate_says_so(built):
    """U142: an adoption alone is no write, so no record is said to be replaced."""
    cfg, _fake, held = built
    recorded = ledger.set_playlist(cfg, NAME)
    folder_name = f"Downloaded Sets {recorded.year}"
    ledger.reserve_set_folder(cfg, folder_name, lambda: "gone-from-the-account")
    folder = held.create_folder(folder_name)
    made_by_hand = len(held.folders_created)
    held.placed[recorded.remote_id] = folder
    # A SET MARKED BY HAND BEFORE U242, its old prefix still on it.
    held.titles[recorded.remote_id] = f"DOWNLOADED {NAME}"
    argv = ["export", "archive", NAME, "--xml", str(_landed(cfg))]
    asked = _asked(argv)
    shown = asked["cause"]["detail"]["shown"]
    assert "recorded folder" not in shown
    assert shown["nothing to write"] == "the playlist is already in its folder and held as taken"
    done = _archived(_landed(cfg))
    assert done["outcome"] == "no_op"
    assert held.moves == [] and held.renamed == []
    assert len(held.folders_created) == made_by_hand
    assert ledger.set_folder(cfg, folder_name) == "gone-from-the-account"
    held.titles[recorded.remote_id] = "My Own Title"
    asked = _asked(argv)
    assert "as a person set it" in asked["cause"]["detail"]["shown"]["nothing to write"]


def test_two_folders_named_as_the_year_refuse_and_write_nothing(built):
    cfg, _fake, held = built
    year = ledger.set_playlist(cfg, NAME).year
    held.folder_names.update({"one": f"Downloaded Sets {year}", "two": f"Downloaded Sets {year}"})
    code, refused = drive(["export", "archive", NAME, "--xml", str(_landed(cfg))])
    assert code == int(ExitCode.PRECONDITION), refused
    assert refused["cause"]["reason"] == "export-set-ambiguous"
    assert f"Downloaded Sets {year}" in refused["cause"]["message"]
    assert held.moves == [] and held.renamed == []


def test_a_playlist_retitled_by_a_person_is_filed_and_its_title_left(built):
    cfg, _fake, held = built
    playlist = ledger.set_playlist(cfg, NAME).remote_id
    held.titles[playlist] = "My Own Title"
    done = _archived(_landed(cfg))
    assert held.placed.get(playlist) and held.renamed == []
    assert any(w["code"] == "export-archive-changed-since-plan" for w in done["warnings"])
    assert mark_record.MarkRecord(cfg).taken() == {}


def test_a_name_with_a_slash_finds_the_set_it_named_at_build(account):
    cfg, _fake, held = account
    _built(_tracklist(cfg), "apply", "--name", "Live / Boiler Room")
    assert held.created == ["Live - Boiler Room"]
    done = _archived(_landed(cfg), name="Live / Boiler Room")
    assert done["outcome"] == "ok" and held.renamed == []
    assert ledger.set_playlist(cfg, "Live - Boiler Room").remote_id in (
        mark_record.MarkRecord(cfg).taken_ids()
    )


def test_a_playlist_the_folder_does_not_list_yet_is_not_renamed_or_blamed(built, monkeypatch):
    cfg, _fake, held = built
    lagging = {"on": True}
    listed = held.folder_playlists
    def folder_playlists(folder_id):
        return {} if lagging["on"] else listed(folder_id)
    monkeypatch.setattr(held, "folder_playlists", folder_playlists)
    done = _archived(_landed(cfg))
    assert held.moves and held.renamed == []
    (warning,) = [w for w in done["warnings"] if w["code"] == "export-archive-changed-since-plan"]
    assert "not yet listed" in warning["message"] and "retitled" not in warning["message"]
    lagging["on"] = False
    held.moves.clear()
    done = _archived(_landed(cfg))
    assert held.moves == [] and held.renamed == []
    assert ledger.set_playlist(cfg, NAME).remote_id in mark_record.MarkRecord(cfg).taken_ids()


def test_an_archive_with_no_landed_file_refuses_before_anything(built):
    cfg, _fake, held = built
    missing = cfg.library.root / "landed" / "never_inboxed.xml"
    code, refused = drive(["export", "archive", NAME, "--xml", str(missing)])
    assert code == int(ExitCode.PRECONDITION), refused
    assert refused["cause"]["reason"] == "sync-marks-blocked"
    assert held.moves == [] and held.folders_created == []


def test_an_archive_of_a_set_never_made_says_so(account):
    cfg, _fake, held = account
    done = _archived(_landed(cfg), name="Never Made")
    assert done["outcome"] == "no_op"
    assert [w["code"] for w in done["warnings"]] == ["export-archive-nothing-built"]


def test_sync_unmark_takes_the_archive_mark_off_again(built):
    cfg, fake, held = built
    _archived(_landed(cfg))
    listed = held.titles.items()
    fake.account = [AccountPlaylist(playlist_id=p, name=t, tracks=None) for p, t in listed]
    held.renamed.clear()
    code, done = _two_acts(["sync", "unmark", "--pass", "set-batch"], "sync.unmark.confirm")
    assert code == int(ExitCode.OK), done
    assert held.renamed == [], "a release writes nothing on the account (U242)"
    assert mark_record.MarkRecord(cfg).taken_ids() == frozenset()


# 3b. The one gated loop both backfills share (U309)
def _loop(option: str, apply, *plans: tuple[str, bool]) -> dict:
    """The shared loop over ``plans`` (name, writes), its gate answered ``option``."""
    ctx = SimpleNamespace(
        gate=SimpleNamespace(require=lambda *_a, **_k: option),
        entry=SimpleNamespace(gates=(BUILD,)),
        envelope=lambda **shown: shown)
    planned = [SimpleNamespace(name=name, writes=writes) for name, writes in plans]
    payload = {"totals": {"writes": True}}
    backfill = set_cli._SET_BACKFILL
    return set_cli._gate_then_apply_each(ctx, None, payload, {}, [], planned, apply, backfill)


def test_a_backfill_whose_gate_was_aborted_applies_nothing():
    """A backfill gate answered abort applies nothing and is a no op."""
    asked = []
    done = _loop("abort", lambda _cfg, one: (asked.append(one), [], True), ("a", True))
    assert (asked, done["outcome"]) == ([], set_cli.Outcome.NO_OP)


def test_a_backfill_skips_the_planless_and_names_only_what_wrote():
    """A plan writing nothing is never applied, and a set is named done only if it wrote."""
    asked = []

    def apply(_cfg, one):
        asked.append(one.name)
        return None, [], one.name == "wrote"
    done = _loop("apply", apply, ("planless", False), ("wrote", True), ("unchanged", True))
    assert asked == ["wrote", "unchanged"]
    assert done["data"]["totals"]["applied"] == {"playlists": ["wrote"]}


def test_a_backfill_failing_before_anything_landed_raises_it_as_is():
    """A failure before any set landed is raised as it was, not as a part way failure."""
    boom = RuntimeError("the account dropped the first write")

    def apply(_cfg, _one):
        raise boom
    with pytest.raises(RuntimeError) as raised:
        _loop("apply", apply, ("first", True))
    assert raised.value is boom


# 4. Add only but through the prune, by the suite's own scan
_SET_PATH = [Path(sets.__file__), *sorted(Path(set_cli.__file__).parent.glob("set_*.py"))]


def _called(source: Path) -> list[tuple[str, str]]:
    """Each attribute call in ``source``, as ``(what it is called on, its name)``."""
    return [
        (node.func.value.id if isinstance(node.func.value, ast.Name) else "", node.func.attr)
        for node in ast.walk(ast.parse(source.read_text(encoding="utf-8")))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    ]


@pytest.mark.parametrize("source", _SET_PATH)
def test_no_removal_shape_appears_in_the_set_path(source):
    words = ("remove", "delete", "unheart", "clear")
    assert not {name for _on, name in _called(source) if any(word in name for word in words)}


def test_the_set_paths_one_removal_is_the_prunes_own_apply():
    """U1151. Anything taken off goes through ``prune.apply``, once, from the set's apply."""
    applied = {
        source.name: [one for one in _called(source) if one == ("prune", "apply")]
        for source in _SET_PATH
    }
    assert {name: calls for name, calls in applied.items() if calls} == {
        "sets.py": [("prune", "apply")]
    }


# ── R-2634: a continue applies the plan its gate showed ─────────────────────


def _record(run_id: str) -> dict:
    return json.loads(gates.run_path(run_id).read_text())


def _continue(refused: dict, argv: list[str], option: str = "apply") -> tuple[int, dict]:
    run_id = refused["run_id"]
    code, decided = drive(["run", "decide", run_id, BUILD, option, "--actor", "a-person"])
    assert code == int(ExitCode.OK), decided
    return drive(["--run", run_id, *argv])


def _set_argv(cfg, rows=ROWS) -> list[str]:
    return ["export", "set", str(_tracklist(cfg, rows=rows))]


def test_a_continue_applies_the_shown_plan_when_a_search_answers_otherwise(account):
    cfg, fake, held = account
    argv = _set_argv(cfg)
    refused = _asked(argv)
    shown = refused["cause"]["detail"]["shown"]
    searched = len(fake.searched_for)
    assert searched == len(ROWS), "the planning run searched every row"
    # A minute later the provider answers otherwise: the fifth row has an exact hit.
    fake.searches[FIVE] = [Hit("tid-5", *FIVE)]
    code, done = _continue(refused, argv)
    assert code == int(ExitCode.OK), done
    assert len(fake.searched_for) == searched, "the continue searches nothing"
    (playlist,) = held.playlists
    assert held.playlists[playlist] == ["tid-1", "tid-2", "tid-3", "tid-4"]
    assert done["data"]["digest"] == shown["digest"]
    assert [row["action"] for row in _tracks(done)] == ["add"] * 4 + ["unmatched"]


def test_a_continue_spends_no_search_even_while_the_gate_waits(account):
    cfg, fake, _held = account
    argv = _set_argv(cfg)
    refused = _asked(argv)
    searched = len(fake.searched_for)
    fake.searches[FIVE] = [Hit("tid-5", *FIVE)]
    code, again = drive(["--run", refused["run_id"], *argv])
    assert code == int(ExitCode.DECISION_REQUIRED), again
    assert len(fake.searched_for) == searched
    shown = again["cause"]["detail"]["shown"]
    assert shown["digest"] == refused["cause"]["detail"]["shown"]["digest"]
    assert set_frozen.CHANGED not in shown


def test_a_track_put_on_by_hand_before_the_continue_refuses_and_names_it(built):
    cfg, fake, held = built
    fake.searches[FIVE] = [Hit("tid-5", *FIVE)]
    argv = _set_argv(cfg)
    refused = _asked(argv)
    assert refused["cause"]["detail"]["shown"]["tracks"].startswith("1 to add")
    (playlist,) = held.playlists
    held.playlists[playlist].append("tid-5")  # a person puts it on by hand
    chunks = list(held.chunks)
    code, stale = _continue(refused, argv)
    assert code == int(ExitCode.DECISION_STALE), stale
    changed = stale["cause"]["detail"]["shown"][set_frozen.CHANGED]
    assert changed == [f"{NAME}: no longer adds Artist Five - Title Five"]
    assert held.chunks == chunks, "nothing was written"


def test_a_playlist_another_run_made_meanwhile_is_named_and_never_made_twice(account):
    cfg, _fake, held = account
    argv = _set_argv(cfg)
    refused = _asked(argv)
    _built(_tracklist(cfg))  # another run makes the playlist before this one continues
    (playlist,) = held.playlists
    code, stale = _continue(refused, argv)
    assert code == int(ExitCode.DECISION_STALE), stale
    changed = stale["cause"]["detail"]["shown"][set_frozen.CHANGED]
    assert f"{NAME}: action was 'create', now 'reuse'" in changed
    assert f"{NAME}: remote_id was '', now {playlist!r}" in changed
    assert f"{NAME}: no longer adds Artist One - Title One" in changed
    # Continued again with no new answer, it names what moved since the answer.
    code, second = drive(["--run", refused["run_id"], *argv])
    assert code == int(ExitCode.DECISION_STALE), second
    assert second["cause"]["detail"]["shown"][set_frozen.CHANGED] == changed
    record = _record(refused["run_id"])["frozen"][BUILD]["writes"]
    assert set(record) == {stale["cause"]["detail"]["expected"], stale["cause"]["detail"]["actual"]}
    # Answered again over the moved plan, it adds nothing and makes nothing.
    code, done = _continue(second, argv)
    assert code == int(ExitCode.OK), done
    assert done["outcome"] == "no_op" and held.created == [NAME]


def test_a_run_recorded_with_no_frozen_rows_plans_again_and_still_binds_the_digest(account):
    cfg, fake, held = account
    argv = _set_argv(cfg)
    refused = _asked(argv)
    path = gates.run_path(refused["run_id"])
    record = _record(refused["run_id"])
    assert set(record["frozen"]) == {BUILD}
    del record["frozen"]  # as a build before R-2634 recorded it
    path.write_text(json.dumps(record))
    fake.searches[FIVE] = [Hit("tid-5", *FIVE)]
    code, stale = _continue(refused, argv)
    assert code == int(ExitCode.DECISION_STALE), stale
    assert held.created == [], "nothing unseen is written"
    # The moved plan is frozen now, so its answer applies what it showed.
    searched = len(fake.searched_for)
    code, done = _continue(stale, argv)
    assert code == int(ExitCode.OK), done
    (playlist,) = held.playlists
    assert held.playlists[playlist] == ["tid-1", "tid-2", "tid-3", "tid-4", "tid-5"]
    assert len(fake.searched_for) == searched


def test_a_tracklist_edited_before_the_continue_is_matched_afresh_and_named(account):
    cfg, fake, held = account
    argv = _set_argv(cfg)
    refused = _asked(argv)
    six = ("Artist Six", "Title Six")
    fake.searches[six] = [Hit("tid-6", *six)]
    _tracklist(cfg, rows=(*ROWS, six))  # the same file, a row longer
    code, stale = _continue(refused, argv)
    assert code == int(ExitCode.DECISION_STALE), stale
    changed = stale["cause"]["detail"]["shown"][set_frozen.CHANGED]
    assert changed == [f"{NAME}: now adds Artist Six - Title Six"]
    assert held.created == []


@pytest.mark.parametrize("damage", [
    lambda held: held.update(version=set_frozen.FROZEN_VERSION + 1),
    lambda held: held.update(version=True),
    lambda held: held.pop("sets"),
    lambda held: held.pop("named"),
    lambda held: held.update(named={"tid-1": 1}),
    lambda held: next(iter(held["writes"].values())).update(add=5),
    lambda held: next(iter(held["writes"].values())).pop("remote_id"),
    lambda held: next(iter(held["writes"].values())).pop("add"),
    lambda held: next(iter(held["writes"].values())).update(take=["tid-1", 2]),
    lambda held: held.update(writes=["not", "a", "map"]),
    lambda held: held["writes"].update(other="not a map"),
    lambda held: held["sets"][NAME].pop("listed"),
    lambda held: held["sets"][NAME].update(year=2026),
    lambda held: held["sets"][NAME].update(rows=None),
    lambda held: held["sets"][NAME]["rows"][0].pop("remote_id"),
    lambda held: held["sets"][NAME]["rows"][0].update(position="1"),
    lambda held: held["sets"][NAME]["rows"][0].update(position=True),
    lambda held: held["sets"][NAME]["rows"].append("a row that is no mapping"),
    lambda held: held["sets"].update(other=["not", "a", "set"]),
])
def test_frozen_rows_of_another_shape_are_planned_again_never_trusted(account, damage):
    cfg, fake, held = account
    argv = _set_argv(cfg)
    refused = _asked(argv)
    path = gates.run_path(refused["run_id"])
    record = _record(refused["run_id"])
    damage(record["frozen"][BUILD])
    path.write_text(json.dumps(record))
    searched = len(fake.searched_for)
    code, done = _continue(refused, argv)
    assert code == int(ExitCode.OK), done
    assert len(fake.searched_for) > searched, "planned afresh"
    (playlist,) = held.playlists
    assert held.playlists[playlist] == ["tid-1", "tid-2", "tid-3", "tid-4"]


def test_a_backfill_continue_applies_each_sets_shown_rows_with_no_search(account, monkeypatch):
    cfg, fake, held = account
    names = ("Set A", "Set B")
    listed = [(name, f"id-{n}") for n, name in enumerate(names)]
    monkeypatch.setattr(set_cli, "_inspiration_playlists", lambda _cfg: listed)
    monkeypatch.setattr(set_cli, "_job_for_inspiration_name", lambda _cfg, name: name)
    wanted = tuple(match.Wanted(artist=a, title=t, origin=match.TEXT) for a, t in ROWS)
    monkeypatch.setattr(set_cli, "_wanted_from_job", lambda _cfg, _job: wanted)
    argv = ["export", "set"]
    refused = _asked(argv)
    shown = refused["cause"]["detail"]["shown"]
    searched = len(fake.searched_for)
    assert searched == 2 * len(ROWS)
    fake.searches[FIVE] = [Hit("tid-5", *FIVE)]
    code, done = _continue(refused, argv)
    assert code == int(ExitCode.OK), done
    assert len(fake.searched_for) == searched, "the continue searches nothing"
    assert done["data"]["digest"] == shown["digest"]
    assert held.created == list(names)
    assert all(tracks == ["tid-1", "tid-2", "tid-3", "tid-4"] for tracks in held.playlists.values())


def test_frozen_rows_round_trip_and_name_each_moved_set_and_track():
    rows = (sets.SetRow(1, "A", "One", "t-1", "search"), sets.SetRow(2, "B", "Two", reason="none"))
    held = {"N": set_frozen.Held(rows, "2026", "f1")}
    write = {"kind": "export-set", "name": "N", "action": "create", "remote_id": "", "add": ["t-1"]}
    raw = json.loads(json.dumps(set_frozen.freeze(held, {"d1": write}, {"t-1": "A - One", "t-9": "Z - Gone"})))
    again = set_frozen.thawed(raw)
    assert again is not None and again.sets == held and again.writes == {"d1": write}
    assert again.named == {"t-1": "A - One"}, "a name no write set adds is not kept"
    names = {"t-1": "A - One"}
    one = {"kind": "export-set", "name": "N", "action": "create", "remote_id": "", "add": ["t-1", "t-2"]}
    assert set_frozen.differences(one, one, names) == []
    turned = {**one, "add": ["t-2", "t-1"]}
    assert set_frozen.differences(one, turned, names) == ["N: adds the same tracks in another order"]
    assert set_frozen.differences(one, {**one, "add": ["t-2", "t-3"]}, names) == [
        "N: now adds t-3", "N: no longer adds A - One",
    ]
    other = {**one, "name": "M"}
    backfill = {"kind": "export-set-backfill", "sets": [one]}
    assert set_frozen.differences(backfill, {**backfill, "sets": [other]}, names) == [
        "N: no longer planned", "M: now planned",
    ]
    assert set_frozen.differences(one, {**one, "year": "2027"}, names) == [
        "the write set, in a field this build does not name"
    ]


def test_a_continue_files_the_set_under_the_year_its_gate_planned(account):
    cfg, _fake, _held = account
    argv = _set_argv(cfg)
    refused = _asked(argv)
    path = gates.run_path(refused["run_id"])
    record = _record(refused["run_id"])
    record["frozen"][BUILD]["sets"][NAME]["year"] = "2019"  # planned on the last night of 2019
    path.write_text(json.dumps(record))
    code, done = _continue(refused, argv)
    assert code == int(ExitCode.OK), done
    recorded = ledger.set_playlist(cfg, NAME)
    assert recorded is not None and recorded.year == "2019"


def test_a_title_edited_before_the_continue_is_matched_afresh_never_applied_as_shown(account):
    cfg, fake, held = account
    argv = _set_argv(cfg)
    refused = _asked(argv)
    uno = ("Artist One", "Title Uno")  # the same artist, another title
    fake.searches[uno] = [Hit("tid-uno", *uno)]
    _tracklist(cfg, rows=(uno, *ROWS[1:]))
    searched = len(fake.searched_for)
    code, stale = _continue(refused, argv)
    assert code == int(ExitCode.DECISION_STALE), stale
    assert len(fake.searched_for) == searched + len(ROWS), "matched afresh"
    changed = stale["cause"]["detail"]["shown"][set_frozen.CHANGED]
    assert changed == [
        f"{NAME}: now adds Artist One - Title Uno", f"{NAME}: no longer adds Artist One - Title One",
    ]
    assert held.created == []


def test_a_second_continue_after_a_list_edit_still_names_the_track_by_its_row(account):
    cfg, _fake, _held = account
    argv = _set_argv(cfg)
    refused = _asked(argv)
    _tracklist(cfg, rows=(*ROWS[:2], *ROWS[3:]))  # the third row taken out
    code, first = _continue(refused, argv)
    assert code == int(ExitCode.DECISION_STALE), first
    code, second = drive(["--run", refused["run_id"], *argv])
    assert code == int(ExitCode.DECISION_STALE), second
    said = [f"{NAME}: no longer adds Artist Three - Title Three"]
    assert first["cause"]["detail"]["shown"][set_frozen.CHANGED] == said
    assert second["cause"]["detail"]["shown"][set_frozen.CHANGED] == said


def test_a_backfill_left_with_nothing_missing_names_the_sets_it_no_longer_plans(
    account, monkeypatch
):
    cfg, _fake, _held = account
    listed = [("Set A", "id-0")]
    monkeypatch.setattr(set_cli, "_inspiration_playlists", lambda _cfg: listed)
    monkeypatch.setattr(set_cli, "_job_for_inspiration_name", lambda _cfg, name: name)
    wanted = tuple(match.Wanted(artist=a, title=t, origin=match.TEXT) for a, t in ROWS)
    monkeypatch.setattr(set_cli, "_wanted_from_job", lambda _cfg, _job: wanted)
    argv = ["export", "set"]
    refused = _asked(argv)
    _built(_tracklist(cfg), "apply", "--name", "Set A")  # another run makes it meanwhile
    code, stale = _continue(refused, argv)
    assert code == int(ExitCode.DECISION_STALE), stale
    assert stale["cause"]["detail"]["shown"][set_frozen.CHANGED] == ["Set A: no longer planned"]


# ── R-2638: a backfill broken after creating a set's playlist fills it next ─


FOUR = ["tid-1", "tid-2", "tid-3", "tid-4"]


def _inspiration(monkeypatch, *names: str) -> list[str]:
    """INSPIRATION playlists named ``names``, each with a set job of ``ROWS``."""
    listed = [(name, f"id-{n}") for n, name in enumerate(names)]
    monkeypatch.setattr(set_cli, "_inspiration_playlists", lambda _cfg: listed)
    monkeypatch.setattr(set_cli, "_job_for_inspiration_name", lambda _cfg, name: name)
    wanted = tuple(match.Wanted(artist=a, title=t, origin=match.TEXT) for a, t in ROWS)
    monkeypatch.setattr(set_cli, "_wanted_from_job", lambda _cfg, _job: wanted)
    return ["export", "set"]


def _broken_on_set_b(account, monkeypatch) -> tuple[list[str], dict, dict]:
    """A backfill of A and B whose apply breaks on B's first add, B created and recorded."""
    cfg, _fake, held = account
    argv = _inspiration(monkeypatch, "Set A", "Set B")
    refused = _asked(argv)
    held.fail_on = frozenset({"pl-2"})
    code, broke = _continue(refused, argv)
    assert code != int(ExitCode.OK), broke
    held.fail_on = frozenset()
    assert held.created == ["Set A", "Set B"]
    assert held.playlists == {"pl-1": FOUR, "pl-2": []}
    recorded = ledger.set_playlist(cfg, "Set B")
    assert recorded is not None and recorded.remote_id == "pl-2" and not recorded.added
    return argv, refused, broke


def test_a_backfill_broken_on_a_sets_first_add_fills_it_on_the_continue(account, monkeypatch):
    _cfg, fake, held = account
    argv, refused, broke = _broken_on_set_b(account, monkeypatch)
    assert "run crate export set again for the rest" in json.dumps(broke)
    searched = len(fake.searched_for)
    code, stale = _continue(refused, argv)
    assert code == int(ExitCode.DECISION_STALE), stale
    shown = stale["cause"]["detail"]["shown"]
    assert shown["inspiration without account playlist"] == []
    assert shown["recorded empty, filled here"] == ["Set B"]
    assert shown[set_frozen.CHANGED] == [
        "Set A: no longer planned",
        "Set B: action was 'create', now 'reuse'",
        "Set B: remote_id was '', now 'pl-2'",
    ]
    code, done = _continue(refused, argv)
    assert code == int(ExitCode.OK), done
    assert len(fake.searched_for) == searched, "the frozen rows, searched for nothing"
    assert held.created == ["Set A", "Set B"], "no playlist made twice"
    assert held.playlists == {"pl-1": FOUR, "pl-2": FOUR}


def test_a_fresh_backfill_after_the_break_fills_the_recorded_playlist(account, monkeypatch):
    _cfg, _fake, held = account
    argv, _refused, _broke = _broken_on_set_b(account, monkeypatch)
    code, done = _continue(_asked(argv), argv)
    assert code == int(ExitCode.OK), done
    assert held.created == ["Set A", "Set B"]
    assert held.playlists == {"pl-1": FOUR, "pl-2": FOUR}
    code, again = _continue(_asked(argv), argv)
    assert code == int(ExitCode.OK), again
    assert held.playlists == {"pl-1": FOUR, "pl-2": FOUR}, "a filled set is skipped after"


@pytest.mark.parametrize("left", ["added", "refused", "on the account"])
def test_a_recorded_set_holding_a_track_is_still_skipped(account, monkeypatch, left):
    """Added or refused in the ledger, or on the account with the ledger empty (U1105)."""
    cfg, _fake, held = account
    argv = _inspiration(monkeypatch, "Set A")
    held.playlists["pl-9"] = ["tid-9"] if left == "on the account" else []
    ledger.record_found_set_playlist(cfg, "Set A", "pl-9", "2026")
    if left != "on the account":
        ledger.record_set_tracks(cfg, "Set A", **{left: ["tid-1"]})
    refused = _asked(argv)
    shown = refused["cause"]["detail"]["shown"]
    assert shown["inspiration without account playlist"] == ["none"]
    assert shown["already on the account"] == ["Set A"]
    code, done = _continue(refused, argv)
    assert code == int(ExitCode.OK), done
    assert held.created == [] and held.added == []


@pytest.mark.parametrize("others", [("Set A", "Set B", "Set C"), ("Set A", "Set B")])
def test_a_recorded_playlist_the_account_cannot_read_is_named_and_stops_no_set(
    account, monkeypatch, others
):
    """A person deleted the empty playlist: named for a later sitting, the rest planned."""
    _cfg, _fake, held = account
    _broken_on_set_b(account, monkeypatch)
    argv = _inspiration(monkeypatch, *others)
    read = held.playlist_tracks

    def deleted(playlist_id: str) -> tuple[str, ...]:
        if playlist_id == "pl-2":
            raise refuse("internal-error", "the provider has no playlist 'pl-2'", origin=("test",))
        return read(playlist_id)

    held.playlist_tracks = deleted
    refused = _asked(argv)
    shown = refused["cause"]["detail"]["shown"]
    (said,) = shown["left for a later sitting"]
    assert said.startswith("Set B: its recorded playlist pl-2 could not be read on the account")
    missing = ["Set C"] if "Set C" in others else ["none"]
    assert shown["inspiration without account playlist"] == missing
    code, done = _continue(refused, argv)
    assert code == int(ExitCode.OK), done
    assert held.created == ["Set A", "Set B", *(["Set C"] if "Set C" in others else [])]
    assert [one["code"] for one in done["warnings"]].count("export-set-backfill-unread") == 1


def test_a_recorded_empty_set_with_nothing_matched_is_said_as_not_filled(account, monkeypatch):
    _cfg, _fake, _held = account
    argv, _refused, _broke = _broken_on_set_b(account, monkeypatch)
    rows = tuple(match.Wanted(artist=a, title=t, origin=match.TEXT) for a, t in ROWS)
    unmatched = (match.Wanted(artist=FIVE[0], title=FIVE[1], origin=match.TEXT),)
    monkeypatch.setattr(
        set_cli, "_wanted_from_job", lambda _cfg, job: unmatched if job == "Set B" else rows
    )
    shown = _asked(argv)["cause"]["detail"]["shown"]
    assert shown["recorded empty, filled here"] == []
    assert shown["recorded empty, nothing matched to fill"] == ["Set B"]


def test_the_provider_gates_park_on_the_read_still_stops_the_backfill(account, monkeypatch):
    """Its call ceiling or cooldown is the run's to stop on, never a set left for later."""
    from cratekit.core.jobs import Parked

    _cfg, _fake, held = account
    argv, _refused, _broke = _broken_on_set_b(account, monkeypatch)
    ceiling = refuse("unavailable-transient", "the provider gate parked the run", origin=("test",))

    def parked(_playlist_id: str) -> tuple[str, ...]:
        raise Parked(ceiling.cause)

    held.playlist_tracks = parked
    code, stopped = drive(argv)
    assert code != int(ExitCode.DECISION_REQUIRED), stopped
    assert "the provider gate parked the run" in json.dumps(stopped)


# ── U1151: a rerun with --prune takes off what it added that the list no longer names ──

#: The five tracks the account names, so a take off is said by artist and title.
NAMED = {f"tid-{index}": row for index, row in enumerate(ROWS, start=1)}


def _pruning(cfg, rows=ROWS, option: str = "apply") -> dict:
    return _built(_tracklist(cfg, rows=rows), option, "--prune")


def _set_record(cfg) -> ledger.SetPlaylist:
    record = ledger.set_playlist(cfg, NAME)
    assert record is not None
    return record


def _of(done: dict, action: str) -> list[dict]:
    return [item for item in done["data"]["items"] if item["action"] == action]


@pytest.fixture
def named(built):
    """``built``, its account naming each of the five tracks by its row."""
    built[2].names.update(NAMED)
    return built


def test_a_struck_lines_track_is_taken_off_forgotten_and_said_by_name(named):
    cfg, _fake, held = named
    (playlist,) = held.playlists
    struck = (*ROWS[:2], *ROWS[3:])
    done = _pruning(cfg, rows=struck)
    assert held.playlists[playlist] == ["tid-1", "tid-2", "tid-4"]
    assert held.taken == [(playlist, ("tid-3",))]
    (gone,) = _of(done, set_cli.TAKE_OFF)
    assert (gone["id"], gone["artist"], gone["title"]) == ("tid-3", "Artist Three", "Title Three")
    assert done["data"]["totals"]["take_off"] == 1
    assert done["data"]["totals"]["applied"]["taken"] == 1
    assert "tid-3" not in _set_record(cfg).added
    # Forgotten, so a list naming it again adds it again rather than calling it taken off.
    again = _built(_tracklist(cfg))
    assert [row["action"] for row in _tracks(again)][2] == set_cli.ADD
    assert held.playlists[playlist][-1] == "tid-3"


def test_the_gate_shows_adds_and_take_offs_apart_and_its_digest_covers_both(named):
    cfg, fake, _held = named
    fake.searches[FIVE] = [Hit("tid-5", *FIVE)]
    struck = (*ROWS[:2], *ROWS[3:])
    refused = _asked(["export", "set", str(_tracklist(cfg, rows=struck)), "--prune"])
    shown = refused["cause"]["detail"]["shown"]
    assert shown["tracks"].startswith("1 to add, 1 to take off")
    assert shown["take off"] == ["Artist Three - Title Three"]
    assert shown["removes"].startswith("only tracks export set added")
    plain = _asked(["export", "set", str(_tracklist(cfg, rows=struck))])
    assert plain["cause"]["detail"]["shown"]["digest"] != shown["digest"]


def test_a_hand_added_track_stays_and_is_named_as_left(named):
    cfg, _fake, held = named
    (playlist,) = held.playlists
    held.playlists[playlist].append("tid-hand")
    held.names["tid-hand"] = ("Someone Else", "Put There By Hand")
    done = _pruning(cfg, rows=(*ROWS[:2], *ROWS[3:]))
    assert held.playlists[playlist] == ["tid-1", "tid-2", "tid-4", "tid-hand"]
    (left,) = _of(done, set_cli.LEFT)
    assert (left["id"], left["why"]) == ("tid-hand", sets.HAND_ADDED)
    assert done["data"]["totals"]["left_alone"] == 1


def test_the_screen_names_a_hand_added_track_as_left(named):
    cfg, _fake, held = named
    (playlist,) = held.playlists
    held.playlists[playlist].append("tid-hand")
    held.names["tid-hand"] = ("Someone Else", "Put There By Hand")
    refused = _asked(["export", "set", str(_tracklist(cfg)), "--prune"])
    shown = refused["cause"]["detail"]["shown"]
    assert shown["left on the playlist"] == [f"Someone Else - Put There By Hand: {sets.HAND_ADDED}"]
    assert shown["take off"].startswith("nothing")


def test_a_duplicate_version_the_list_now_matches_once_keeps_the_matched_one(account):
    cfg, fake, held = account
    extended = ("Artist Two", "Title Two (Extended Mix)")
    fake.searches[("Artist Two", "Title Two Extended Mix")] = [Hit("tid-2x", *extended)]
    held.names.update({**NAMED, "tid-2x": extended})
    _built(_tracklist(cfg, rows=(*ROWS, extended)))
    (playlist,) = held.playlists
    assert "tid-2x" in held.playlists[playlist]
    done = _pruning(cfg)
    assert held.playlists[playlist] == ["tid-1", "tid-2", "tid-3", "tid-4"]
    assert [item["id"] for item in _of(done, set_cli.TAKE_OFF)] == ["tid-2x"]


def test_a_playlist_the_ledger_records_no_set_under_refuses_before_anything(account):
    cfg, fake, held = account
    code, refused = drive(["export", "set", str(_tracklist(cfg)), "--prune"])
    assert fake.searched_for == [], "refused before any row is searched"
    assert code != int(ExitCode.DECISION_REQUIRED), refused
    assert refused["cause"]["reason"] == "outbound-remove-refused"
    assert refused["cause"]["detail"]["problem"] == "not-a-set"
    assert held.created == [] and held.taken == []


def test_a_set_the_ledger_no_longer_vouches_for_refuses(named, monkeypatch):
    cfg, _fake, held = named
    monkeypatch.setattr(ledger, "product_made", lambda _cfg, _playlist: False)
    code, refused = drive(["export", "set", str(_tracklist(cfg, rows=ROWS[:2])), "--prune"])
    assert code != int(ExitCode.DECISION_REQUIRED), refused
    assert refused["cause"]["detail"]["problem"] == "not-a-set"
    assert held.taken == []


@pytest.mark.parametrize("extra", [[], ["--rename", "JOB"]])
def test_a_prune_with_no_tracklist_or_with_a_rename_refuses(account, extra):
    cfg, _fake, held = account
    argv = ["export", "set", *([] if not extra else [str(_tracklist(cfg))]), "--prune", *extra]
    code, refused = drive(argv)
    assert code != int(ExitCode.DECISION_REQUIRED), refused
    assert refused["cause"]["detail"]["problem"] == "prune-needs-tracklist"
    assert held.created == [] and held.taken == []


def test_a_stale_gate_after_a_change_on_the_account_refuses_and_names_it(named):
    cfg, _fake, held = named
    (playlist,) = held.playlists
    argv = ["export", "set", str(_tracklist(cfg, rows=(*ROWS[:2], *ROWS[3:]))), "--prune"]
    refused = _asked(argv)
    held.playlists[playlist].remove("tid-3")  # a person takes it off by hand meanwhile
    code, stale = _continue(refused, argv)
    assert code == int(ExitCode.DECISION_STALE), stale
    changed = stale["cause"]["detail"]["shown"][set_frozen.CHANGED]
    assert changed == [f"{NAME}: no longer takes off Artist Three - Title Three"]
    assert held.taken == [], "nothing was taken off"
    assert "tid-3" in _set_record(cfg).added


def test_zero_removals_plans_adds_only_at_the_add_only_digest(named):
    cfg, fake, held = named
    fake.searches[FIVE] = [Hit("tid-5", *FIVE)]
    plain = _asked(["export", "set", str(_tracklist(cfg))])["cause"]["detail"]["shown"]
    pruned = _asked(["export", "set", str(_tracklist(cfg)), "--prune"])["cause"]["detail"]["shown"]
    assert pruned["digest"] == plain["digest"]
    done = _pruning(cfg)
    assert _of(done, set_cli.TAKE_OFF) == [] and held.taken == []
    (playlist,) = held.playlists
    assert held.playlists[playlist][-1] == "tid-5"


def test_a_rerun_without_prune_takes_nothing_off_and_says_how_many_it_would(named):
    cfg, _fake, held = named
    (playlist,) = held.playlists
    argv = ["export", "set", str(_tracklist(cfg, rows=ROWS[:2]))]
    shown = _asked(argv)["cause"]["detail"]["shown"]
    assert shown["not taken off"].startswith("2 track(s) this verb added")
    assert shown["removes"] == set_cli.REMOVES_NOTHING
    done = _built(_tracklist(cfg, rows=ROWS[:2]))
    assert done["outcome"] == "no_op" and held.taken == []
    assert held.playlists[playlist] == ["tid-1", "tid-2", "tid-3", "tid-4"]
    assert "take_off" not in done["data"]["totals"]


def test_a_track_an_unmatched_line_may_name_is_left_and_said(named):
    cfg, fake, held = named
    del fake.searches[ROWS[2]]  # the third line now matches nothing
    done = _pruning(cfg)
    (playlist,) = held.playlists
    assert held.playlists[playlist] == ["tid-1", "tid-2", "tid-3", "tid-4"]
    assert [(item["id"], item["why"]) for item in _of(done, set_cli.LEFT)] == [
        ("tid-3", sets.RESEMBLES)
    ]
    assert held.taken == []


def test_a_list_with_no_line_matched_takes_nothing_off(named):
    cfg, fake, held = named
    fake.searches.clear()
    done = _pruning(cfg)
    (playlist,) = held.playlists
    assert held.playlists[playlist] == ["tid-1", "tid-2", "tid-3", "tid-4"]
    (left,) = [item for item in _of(done, set_cli.LEFT) if item["kind"] == "playlist"]
    assert (left["why"], left["would"]) == (sets.NONE_MATCHED, 4)
    assert held.taken == []
    plain = _asked(["export", "set", str(_tracklist(cfg))])["cause"]["detail"]["shown"]
    pruned = _asked(["export", "set", str(_tracklist(cfg)), "--prune"])["cause"]["detail"]["shown"]
    assert pruned["digest"] == plain["digest"]


@pytest.mark.parametrize("struck", [True, False], ids=["line-struck", "line-unmatched"])
def test_a_track_a_person_already_took_off_stays_recorded_and_is_never_put_back(named, struck):
    """Round one's finding: forgetting it would put the person's removal back later."""
    cfg, fake, held = named
    (playlist,) = held.playlists
    held.playlists[playlist].remove("tid-3")  # a person took it off before the corrected run
    if not struck:
        del fake.searches[ROWS[2]]  # its line is still there and matches nothing this run
    rows = (*ROWS[:2], *ROWS[3:]) if struck else ROWS
    refused = _asked(["export", "set", str(_tracklist(cfg, rows=rows)), "--prune"])
    shown = refused["cause"]["detail"]["shown"]
    assert shown["left in the record"].startswith("1 track(s) this verb added")
    assert shown["digest"] == _asked(
        ["export", "set", str(_tracklist(cfg, rows=rows))]
    )["cause"]["detail"]["shown"]["digest"]
    done = _pruning(cfg, rows=rows)
    assert done["outcome"] == "no_op" and held.taken == []
    assert "tid-3" in _set_record(cfg).added
    fake.searches[ROWS[2]] = [Hit("tid-3", *ROWS[2])]
    again = _built(_tracklist(cfg))
    assert [row["action"] for row in _tracks(again)][2] == set_cli.TAKEN_OFF
    assert "tid-3" not in held.playlists[playlist]


@pytest.mark.parametrize("account_title", ["Title Three (Original Mix)", "Three"])
def test_an_unmatched_lines_title_held_in_the_tracks_or_holding_it_leaves_it(named, account_title):
    """Either title's words inside the other's: the line may still name the track."""
    cfg, fake, held = named
    held.names["tid-3"] = ("Artist Three", account_title)
    del fake.searches[ROWS[2]]
    done = _pruning(cfg)
    assert [(item["id"], item["why"]) for item in _of(done, set_cli.LEFT)] == [
        ("tid-3", sets.RESEMBLES)
    ]
    assert held.taken == []


def test_a_playlist_recorded_anew_between_plan_and_apply_takes_nothing_off(named, monkeypatch):
    cfg, _fake, held = named
    path = _tracklist(cfg, rows=(*ROWS[:2], *ROWS[3:]))
    original = ledger.reserve_set_playlist

    def other(cfg_, name, year, create):
        original(cfg_, name, year, create)
        return "another-playlist", False

    refused = _asked(["export", "set", str(path), "--prune"])
    monkeypatch.setattr(ledger, "reserve_set_playlist", other)
    code, failed = _continue(refused, ["export", "set", str(path), "--prune"])
    assert code != int(ExitCode.OK), failed
    assert failed["cause"]["detail"]["problem"] == "moved"
    assert held.taken == [] and "tid-3" in _set_record(cfg).added


def test_a_removal_failing_after_one_chunk_landed_names_what_was_taken_off(named, monkeypatch):
    cfg, _fake, held = named
    monkeypatch.setattr(sets.prune, "CHUNK", 1)
    held.transient = True  # the provider refuses, as a lost connection does
    held.fail_after = held._writes + 1  # the first removal lands, the second fails
    code, failed = _build(_tracklist(cfg, rows=ROWS[:2]), "apply", "--prune")
    assert code != int(ExitCode.OK), failed
    assert "and 1 track(s) taken off" in failed["cause"]["message"]
    assert failed["cause"]["detail"]["taken"] == ["tid-3"]
    record = _set_record(cfg)
    assert "tid-3" not in record.added and "tid-4" in record.added
    assert "with --prune if it was asked" in json.dumps(failed)


def test_a_track_held_twice_is_left_as_a_persons_copy(named):
    cfg, _fake, held = named
    (playlist,) = held.playlists
    held.playlists[playlist].append("tid-3")
    done = _pruning(cfg, rows=(*ROWS[:2], *ROWS[3:]))
    assert [(item["id"], item["why"]) for item in _of(done, set_cli.LEFT)] == [
        ("tid-3", set_cli._TWICE)
    ]
    assert held.taken == []
    plain = _asked(["export", "set", str(_tracklist(cfg, rows=(*ROWS[:2], *ROWS[3:])))])
    pruned = _asked(["export", "set", str(_tracklist(cfg, rows=(*ROWS[:2], *ROWS[3:]))), "--prune"])
    assert pruned["cause"]["detail"]["shown"]["digest"] == plain["cause"]["detail"]["shown"]["digest"]


def test_a_removal_failing_after_the_adds_names_both_halves(named):
    cfg, fake, held = named
    fake.searches[FIVE] = [Hit("tid-5", *FIVE)]
    held.fail_after = held._writes + 1  # the add lands, the removal fails
    code, failed = _build(_tracklist(cfg, rows=(*ROWS[:2], *ROWS[3:])), "apply", "--prune")
    assert code != int(ExitCode.OK), failed
    assert "1 track(s) added" in failed["cause"]["message"]
    assert failed["cause"]["detail"]["taken"] == []
    record = _set_record(cfg)
    assert "tid-5" in record.added and "tid-3" in record.added


def test_a_removal_failing_before_any_chunk_landed_names_no_take_off(named):
    """R-2790: nothing taken off, so the failure says no "taken off" clause, not a zero."""
    cfg, _fake, held = named
    held.fail_after = held._writes  # the first removal is the first write, and fails
    code, failed = _build(_tracklist(cfg, rows=(*ROWS[:2], *ROWS[3:])), "apply", "--prune")
    assert code != int(ExitCode.OK), failed
    message = failed["cause"]["message"]
    assert "0 track(s) added" in message, message
    assert "taken off" not in message, message
    assert failed["cause"]["detail"]["taken"] == []
    assert "tid-3" in _set_record(cfg).added


def test_plan_set_asked_to_take_off_from_no_set_refuses(account):
    """R-2790: ``plan_set``'s own layer refuses a prune of a name no set is recorded under."""
    cfg, _fake, held = account
    with pytest.raises(CratekitError) as refused:
        sets.plan_set(cfg, "Made Up Set", (), held, year="2026", take_off=True)
    assert refused.value.cause.reason == "outbound-remove-refused"
    assert "records no set playlist under 'Made Up Set'" in refused.value.cause.message
    assert held.playlists == {}


def test_a_row_crediting_its_remixer_is_matched_to_the_catalogues_credit(account):
    """U1164: the row bills the remixer as an artist, the catalogue credits the original alone."""
    cfg, fake, _held = account
    line = ("Lumen & Orrin", "Cloudy Harbour (Orrin Remix)")
    fake.searches[("Lumen & Orrin", "Cloudy Harbour Orrin Remix")] = [
        Hit("tid-remix", "Lumen", "Cloudy Harbour", version="Orrin Remix"),
        Hit("tid-other", "Lumen", "Cloudy Harbour", version="Pell Remix"),
    ]
    done = _built(_tracklist(cfg, (*ROWS[:4], line)), "abort")
    fifth = _tracks(done)[4]
    assert fifth["action"] == "add", fifth
    assert done["data"]["totals"]["unmatched"] == 0


# ── R-2966: a set's playlist served stale is never read as tracks a person took off ──


@pytest.mark.parametrize("extra", [(), ("--prune",)], ids=["plain", "prune"])
def test_a_set_playlist_served_stale_refuses_and_writes_nothing(built, monkeypatch, extra):
    """Declares 58 and serves the 8 a person put first, the set's own four not among them."""
    cfg, _fake, held = built
    provider = lagged(cfg, monkeypatch, held, "pl-1", before=54)
    before = (list(held.playlists["pl-1"]), list(held.added), ledger.set_playlist(cfg, NAME))
    argv = ["export", "set", str(_tracklist(cfg)), *extra]
    code, refused = drive(argv)
    assert code == int(ExitCode.UPSTREAM_UNAVAILABLE), refused
    said_stale(refused["cause"], "run crate export set again")
    assert (held.playlists["pl-1"], held.added, ledger.set_playlist(cfg, NAME)) == before
    provider.served_first, provider.reads = None, 0
    _asked(argv)
    assert provider.reads == 1, "a whole playlist asked for more than its own read"
    rows = _tracks(_built(_tracklist(cfg), "abort", *extra))
    assert [row["action"] for row in rows][:5] == [*["already"] * 4, "unmatched"]


def test_a_set_playlist_holding_a_withheld_track_reads_as_before(built, monkeypatch):
    """Counted and never listed is not stale: that one track is said as taken off, as it was."""
    cfg, _fake, held = built
    lagged(cfg, monkeypatch, held, "pl-1", before=54, served=None, hidden=("tid-2",))
    planned = set_cli.plan_from_wanted(cfg, NAME, match.read_text_lines(
        "".join(f"{a} - {t}\n" for a, t in ROWS)
    )).planned
    assert planned.taken_off == {"tid-2"}
    assert planned.on_playlist == {"tid-1", "tid-3", "tid-4"} and planned.add == ()


def test_a_recorded_set_with_no_track_noted_and_served_stale_is_not_filled(account, monkeypatch):
    """Served as empty from before its tracks were put on, it is named and left (U1105)."""
    cfg, _fake, held = account
    argv = _inspiration(monkeypatch, "Set A")
    held.playlists["pl-9"] = ["tid-9", "tid-8"]
    ledger.record_found_set_playlist(cfg, "Set A", "pl-9", "2026")
    lagged(cfg, monkeypatch, held, "pl-9", served=0)
    (said,) = _asked(argv)["cause"]["detail"]["shown"]["left for a later sitting"]
    assert "served stale" in said and "run crate export set again with no tracklist" in said
    assert held.added == []
