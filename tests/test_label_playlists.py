"""R-835: a followed label becomes a folder of year playlists on the account."""

from __future__ import annotations

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest

from cratekit.cli import registry
from cratekit.core import config
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.label import catalogue, playlists_cli
from cratekit.label import registry as labels
from cratekit.label.catalogue import AccountPlaylist
from cratekit.modules.outbound import folders, ledger, tidal_account
from cratekit.modules.outbound.account import provider_failure
from cratekit.sync import mark_record
from cratekit.sync import playlists as sync_playlists
from tests import outbound_fakes
from tests.cli_drive import drive
from tests.label_fakes import (
    FakeCatalogue,
    FakePagedArtist,
    FakeRelease,
    FakeTrack,
    UnreadableCatalogue,
    catalogue_factory,
)
from tests.modules.test_reports import _close, _collection, _document, _folder, _playlist
from tests.test_label_workers import installed as installed  # noqa: PLC0414 - fixture
from tests.test_label_workers import one_parser as one_parser  # noqa: PLC0414 - fixture
from tests.test_label_workers import register
from tests.test_outbound_stale_count import lagged, said_stale
from tests.test_outbound_workers import bind as bind_account

BUILD = "label.playlists.confirm"
MARK = "label.mark.confirm"
LABEL = "Kompakt"
LABEL_ID = "kompakt"

#: Three years, four releases, seven tracks, and three releases left out for three reasons.
RELEASES = {
    "r1": ([FakeTrack("t1"), FakeTrack("t2")], 2021),
    "r2": ([FakeTrack("t3")], 2022),
    "r3": ([FakeTrack("t4"), FakeTrack("t5")], 2023),
    "r4": ([FakeTrack("t6"), FakeTrack("t7")], 2023),
    # Dated by nothing the seam can read as a year.
    "r5": ([FakeTrack("t8")], None),
    # Not confirmed as the label's.
    "r6": ([FakeTrack("t9")], 2023),
}
LISTED = [
    FakeRelease("r1", year="2021"),
    FakeRelease("r2", year="2022"),
    FakeRelease("r3", year="2023"),
    FakeRelease("r4", year="2023"),
    FakeRelease("r5", year=""),
    FakeRelease("r6", year="2023"),
    # Listed and gone from the provider: no entry in RELEASES.
    FakeRelease("r7", year="2020"),
]


def _took(account) -> list[str]:
    """What the mark holds as taken, having renamed nothing (U242)."""
    assert account.renamed == [], "no verb writes the DOWNLOADED prefix since U242"
    return sorted(mark_record.MarkRecord(config.load()).taken_ids())


def _catalogue(releases=None, listed=None, **kwargs) -> FakeCatalogue:
    return FakeCatalogue(
        artists={LABEL_ID: FakePagedArtist(list(LISTED if listed is None else listed))},
        releases=dict(RELEASES if releases is None else releases),
        confirmed={"r1", "r2", "r3", "r4", "r5", "r7"}, **kwargs)


def _faked(monkeypatch, cfg, fake=None):
    fake = _catalogue() if fake is None else fake
    monkeypatch.setattr(catalogue, "resolve", catalogue_factory(fake))
    account = outbound_fakes.StrictAccount()
    bind_account(monkeypatch, account)
    return cfg, fake, account


@pytest.fixture
def followed(installed, monkeypatch):
    """Kompakt followed through the registry verb, its catalogue and account faked."""
    register(LABEL)
    return _faked(monkeypatch, installed)


@pytest.fixture
def kompakt(installed, monkeypatch):
    """``followed``, with the label written to the registry store without a drive."""
    labels.RegistryStore().add(LABEL)
    return _faked(monkeypatch, installed)


@pytest.fixture
def built(followed):
    """``followed`` with its three years built by the verb's two acts, its kept reads and all."""
    assert _build()[0] == int(ExitCode.OK)
    return followed


def _entry() -> labels.LabelEntry:
    found = labels.RegistryStore().load().resolve(LABEL)
    assert found is not None
    return found


def _plan(cfg, fake, account) -> folders.Plan:
    return folders.plan(cfg, playlists_cli.read_catalogue(cfg, _entry(), fake), account)


def _exits(expected: ExitCode, result: tuple[int, dict]) -> dict:
    code, envelope = result
    assert code == int(expected), envelope
    return envelope


def _refused(argv: list[str], reason: str) -> dict:
    refused = _exits(ExitCode.PRECONDITION, drive(argv))
    assert refused["cause"]["reason"] == reason
    return refused


def _two_acts(argv: list[str], gate: str, option: str = "apply") -> tuple[int, dict]:
    """R34's two acts on an explicit gate, then the run that carries them out."""
    refused = _exits(ExitCode.DECISION_REQUIRED, drive(argv))
    assert refused["cause"]["detail"]["gate"] == gate
    run_id = refused["run_id"]
    _exits(ExitCode.OK, drive(["run", "decide", run_id, gate, option, "--actor", "a-person"]))
    return drive(["--run", run_id, *argv])


def _build(option: str = "apply") -> tuple[int, dict]:
    return _two_acts(["label", "playlists", LABEL], BUILD, option)


def _years(account, folder_id: str) -> dict[str, list[str]]:
    """Each playlist the folder holds, by title, with its tracks."""
    return {
        account.titles[pid]: account.playlists[pid]
        for pid, held in account.placed.items()
        if held == folder_id
    }


def _held(account) -> dict[str, list[str]]:
    """``_years`` of the one folder the account holds."""
    (folder_id,) = account.folder_names
    return _years(account, folder_id)


def test_both_verbs_write_only_the_account_behind_an_explicit_gate():
    """U242: the mark writes only Cratekit's own record, no surface at all."""
    for name, gate in (("label.playlists", BUILD), ("label.mark", MARK)):
        entry = registry.entry(name)
        wanted = {"label.playlists": frozenset({"remote"}), "label.mark": frozenset()}[name]
        assert entry.writes == wanted, name
        assert entry.module_id == "labels" and entry.feature_rows == (23,)
        spec = entry.gates[0]
        assert (spec.name, spec.options, spec.explicit) == (gate, ("apply", "abort"), True)
        assert spec.digest_source == "plan"
    # U191: the build's second gate is the full crawl's; the mark has none.
    assert len(registry.entry("label.mark").gates) == 1
    (_build, crawl) = registry.entry("label.playlists").gates
    assert (crawl.name, crawl.options, crawl.explicit, crawl.digest_source) == (
        playlists_cli.CRAWL_GATE, ("crawl", "abort"), True, "plan",
    )


def test_feature_row_23_is_a_module_row_and_no_longer_deferred():
    assert registry.features_by_row()[23].disposition == "module"


def test_the_mark_prefix_is_the_one_the_sweep_reads():
    assert folders.MARK_PREFIX == sync_playlists.SWEPT_PREFIX


def test_three_years_plan_one_folder_and_three_playlists_with_their_counts(kompakt):
    cfg, fake, account = kompakt
    planned = _plan(cfg, fake, account)
    assert planned.folder_action == folders.CREATE
    assert [(s.year, s.name, s.action, s.move, s.add) for s in planned.years] == [
        ("2021", "Kompakt 2021", folders.CREATE, True, ("t1", "t2")),
        ("2022", "Kompakt 2022", folders.CREATE, True, ("t3",)),
        ("2023", "Kompakt 2023", folders.CREATE, True, ("t4", "t5", "t6", "t7")),
    ]
    read = planned.catalogue
    assert (read.releases, read.undated, read.dropped, read.gone) == (6, 1, 1, 1)
    assert account.created == [] and account.folders_created == []


def test_the_build_asks_before_anything_reaches_the_account(kompakt):
    _cfg, _fake, account = kompakt
    refused = _exits(ExitCode.DECISION_REQUIRED, drive(["label", "playlists", LABEL]))
    shown = refused["cause"]["detail"]["shown"]
    assert shown["year playlists"] == [
        "Kompakt 2021: create it private, put it in the folder, add 2 of 2 track(s)",
        "Kompakt 2022: create it private, put it in the folder, add 1 of 1 track(s)",
        "Kompakt 2023: create it private, put it in the folder, add 4 of 4 track(s)",
    ]
    assert account._writes == 0


def test_a_label_nobody_follows_is_a_plan_of_nothing_still_gated(installed, monkeypatch):
    fake = _catalogue()
    _cfg, _fake, account = _faked(monkeypatch, installed, fake)
    done = _exits(ExitCode.OK, _two_acts(["label", "playlists", "Nobody Follows This"], BUILD))
    assert done["outcome"] == "no_op"
    assert [w["code"] for w in done["warnings"]] == ["label-playlists-not-followed"]
    assert fake.asked_for == [] and account._writes == 0


def test_a_catalogue_read_in_part_is_refused_before_the_gate(installed, monkeypatch):
    labels.RegistryStore().add(LABEL)
    class AlbumsOnly:
        def get_albums(self, limit=None, offset=0):
            return list(LISTED)[offset : offset + (limit or 100)]
    fake = _catalogue()
    fake.artists[LABEL_ID] = AlbumsOnly()
    _cfg, _fake, account = _faked(monkeypatch, installed, fake)
    refused = _refused(["label", "playlists", LABEL], "label-playlists-incomplete")
    assert "gate" not in refused["cause"]["detail"]
    assert account._writes == 0


def test_a_release_whose_tracks_cannot_be_read_refuses_the_plan(installed, monkeypatch):
    labels.RegistryStore().add(LABEL)
    fake = UnreadableCatalogue(
        artists={LABEL_ID: FakePagedArtist(list(LISTED))}, releases=dict(RELEASES))
    _faked(monkeypatch, installed, fake)
    _refused(["label", "playlists", LABEL], "label-playlists-incomplete")


def test_two_root_folders_named_as_the_label_refuse_and_write_nothing(kompakt):
    _cfg, _fake, account = kompakt
    account.folder_names = {"f-a": LABEL, "f-b": LABEL}
    _refused(["label", "playlists", LABEL], "label-playlists-ambiguous")
    assert account._writes == 0


def test_approved_the_account_holds_the_folder_and_three_private_playlists(kompakt):
    cfg, _fake, account = kompakt
    _exits(ExitCode.OK, _build())
    assert account.folders_created == [LABEL]
    (folder_id,) = account.folder_names
    by_year = {"2021": ["t1", "t2"], "2022": ["t3"], "2023": ["t4", "t5", "t6", "t7"]}
    assert _years(account, folder_id) == {f"Kompakt {year}": held for year, held in by_year.items()}
    assert account.private == set(account.placed)
    shape = ledger.label_shape(cfg, LABEL_ID)
    assert shape.folder_id == folder_id
    assert {year: sorted(y.added) for year, y in shape.years.items()} == by_year


def test_declined_nothing_reaches_the_account(kompakt):
    _cfg, _fake, account = kompakt
    done = _exits(ExitCode.OK, _build(option="abort"))
    assert done["outcome"] == "no_op" and account._writes == 0


def test_a_second_run_over_an_unchanged_catalogue_plans_nothing(built):
    cfg, fake, account = built
    writes = account._writes
    planned = _plan(cfg, fake, account)
    assert planned.folder_action == folders.REUSE
    assert not planned.writes, planned
    done = _exits(ExitCode.OK, _build())
    assert done["outcome"] == "no_op"
    assert account._writes == writes


def test_a_new_year_made_by_hand_under_the_folder_is_reused_not_duplicated(built):
    cfg, fake, account = built
    (folder_id,) = account.folder_names
    by_hand = account.create_playlist("Kompakt 2024")
    account.move_to_folder(by_hand, folder_id)
    account.created.clear()
    fake.releases["r8"] = ([FakeTrack("t10")], 2024)
    fake.artists[LABEL_ID] = FakePagedArtist([*LISTED, FakeRelease("r8", year="2024")])
    fake.confirmed = fake.confirmed | {"r8"}
    planned = _plan(cfg, fake, account)
    (adopted,) = [step for step in planned.years if step.year == "2024"]
    assert (adopted.action, adopted.remote_id, adopted.move) == (folders.ADOPT, by_hand, False)
    assert _build()[0] == int(ExitCode.OK)
    assert account.created == []
    assert account.playlists[by_hand] == ["t10"]
    assert ledger.label_shape(cfg, LABEL_ID).years["2024"].remote_id == by_hand


@pytest.mark.parametrize("adopted", [False, True], ids=["recorded", "by-name"])
def test_a_year_playlist_served_stale_refuses_and_writes_nothing(built, monkeypatch, adopted):
    """R-2966. No add is planned from a read that left out what the year holds."""
    cfg, fake, account = built
    (folder_id,) = account.folder_names
    year = "2024" if adopted else "2023"
    if adopted:
        remote_id = account.create_playlist("Kompakt 2024")
        account.move_to_folder(remote_id, folder_id)
        account.playlists[remote_id] += ["t10", "t11"]
    else:
        remote_id = ledger.label_shape(cfg, LABEL_ID).years["2023"].remote_id
    fake.releases["r8"] = ([FakeTrack("t10")], int(year))
    fake.artists[LABEL_ID] = FakePagedArtist([*LISTED, FakeRelease("r8", year=year)])
    fake.confirmed = fake.confirmed | {"r8"}
    provider = lagged(
        cfg, monkeypatch, account, remote_id, before=58 - len(account.playlists[remote_id])
    )
    before = (_years(account, folder_id), list(account.added), ledger.label_shape(cfg, LABEL_ID))
    refused = _exits(ExitCode.UPSTREAM_UNAVAILABLE, drive(["label", "playlists", LABEL]))["cause"]
    said_stale(refused, "run crate label playlists again")
    after = (_years(account, folder_id), account.added, ledger.label_shape(cfg, LABEL_ID))
    assert after == before
    provider.served_first, provider.reads = None, 0
    (step,) = [one for one in _plan(cfg, fake, account).years if one.year == year]
    assert step.add == (() if adopted else ("t10",))
    assert provider.reads == 1, "a whole playlist asked for more than its own read"


def test_a_folder_made_by_hand_at_the_root_is_adopted(kompakt):
    cfg, fake, account = kompakt
    account.folder_names = {"f-hand": LABEL, "f-other": "Another Label"}
    assert _plan(cfg, fake, account).folder_action == folders.ADOPT
    assert _build()[0] == int(ExitCode.OK)
    assert account.folders_created == []
    assert set(account.placed.values()) == {"f-hand"}


def test_two_playlists_named_for_one_year_leave_that_year_alone(kompakt):
    cfg, fake, account = kompakt
    account.folder_names = {"f-hand": LABEL}
    for _ in range(2):
        account.move_to_folder(account.create_playlist("Kompakt 2022"), "f-hand")
    planned = _plan(cfg, fake, account)
    (left,) = [step for step in planned.years if step.year == "2022"]
    assert left.action == folders.AMBIGUOUS and not left.writes


def test_a_refusal_part_way_leaves_what_was_written_recorded_and_a_resume_finishes(kompakt):
    cfg, _fake, account = kompakt
    account.fail_on = frozenset({"Kompakt 2022"})
    failed = _exits(ExitCode.INTERNAL, _build())
    assert "were created" in failed["cause"]["message"]
    shape = ledger.label_shape(cfg, LABEL_ID)
    assert shape.folder_id and set(shape.years) == {"2021"}
    assert sorted(shape.years["2021"].added) == ["t1", "t2"]
    account.fail_on = frozenset()
    _exits(ExitCode.OK, _build())
    assert account.folders_created == [LABEL]
    assert sorted(account.titles.values()) == ["Kompakt 2021", "Kompakt 2022", "Kompakt 2023"]
    (folder_id,) = account.folder_names
    assert _years(account, folder_id)["Kompakt 2021"] == ["t1", "t2"]
    assert len(account.chunks) == 3, "the resume added the first year's tracks again"


def test_a_playlist_made_and_not_yet_moved_is_moved_on_the_resume_and_not_made_again(kompakt):
    cfg, _fake, account = kompakt
    # A move failing on the first year made stops the build between create and move.
    account.fail_on = frozenset({"pl-1"})
    code, _failed = _build()
    assert code == int(ExitCode.INTERNAL)
    assert account.created == ["Kompakt 2021"] and "pl-1" not in account.placed
    account.fail_on = frozenset()
    assert _build()[0] == int(ExitCode.OK)
    assert account.created.count("Kompakt 2021") == 1
    (folder_id,) = account.folder_names
    assert account.placed["pl-1"] == folder_id
    assert account.playlists["pl-1"] == ["t1", "t2"]
    assert ledger.label_shape(cfg, LABEL_ID).years["2021"].remote_id == "pl-1"


def test_a_track_the_provider_will_not_add_is_recorded_and_not_asked_again(kompakt):
    cfg, fake, account = kompakt
    account.unaddable = {"t5"}
    done = _exits(ExitCode.OK, _build())
    assert [w["code"] for w in done["warnings"]] == ["label-playlists-tracks-refused"]
    assert ledger.label_shape(cfg, LABEL_ID).years["2023"].refused == frozenset({"t5"})
    assert not _plan(cfg, fake, account).writes


def test_a_track_taken_off_by_a_person_is_not_put_back(built):
    cfg, fake, account = built
    year = ledger.label_shape(cfg, LABEL_ID).years["2021"].remote_id
    account.playlists[year].remove("t2")
    assert not _plan(cfg, fake, account).writes


def test_a_ledger_written_by_another_verb_keeps_the_label_shape(built):
    """A key ``_load`` forgot would be dropped on every write."""
    cfg, _fake, _account = built
    before = ledger.label_shape(cfg, LABEL_ID)
    ledger.record_heart(cfg, "tid-1")
    ledger.record_playlist(cfg, "crate", "remote-1")
    assert ledger.label_shape(cfg, LABEL_ID) == before


def test_the_sweep_never_reads_a_built_year_playlist_as_intake(built):
    cfg, _fake, _account = built
    built = ledger.label_playlist_ids(cfg)
    assert len(built) == 3
    for playlist_id in built:
        listed = AccountPlaylist(playlist_id=playlist_id, name="Kompakt 2021", tracks=2)
        got = sync_playlists.exclusion(listed, recorded=set(), in_flight=set(), label_built=built)
        assert got is sync_playlists.Excluded.LABEL_FOLDER


def _landed(cfg, name: str = "label-sync-batch", *, label: str = LABEL,
            years: tuple[str, ...] = ("2021", "2022", "2023")) -> Path:
    """An intake file as ``intake land`` leaves one for a label batch, with its tree."""
    rows = [
        (index, f"08A - 124 - Track {index}", f"Artist {index}", f"file://localhost/l/{index}.flac")
        for index in range(1, len(years) + 1)
    ]
    tree = [
        _folder("Record Labels", 1, 1),
        _folder(label, len(years), 2),
        *[line for index, year in enumerate(years, start=1)
          for line in _playlist(f"{label} {year}", [index], 3)],
        _close(2),
        _close(1),
    ]
    folder = cfg.library.root / "landed"
    folder.mkdir(parents=True, exist_ok=True)
    xml = folder / f"{name}_inboxed.xml"
    xml.write_bytes(_document(collection=_collection(rows), root_children=tree, root_count=1))
    return xml


def _reasons(done: dict) -> dict:
    return {item["id"]: item.get("reason") for item in done["data"]["items"]}


def _mark(xml: Path, option: str = "apply") -> tuple[int, dict]:
    return _two_acts(["label", "mark", LABEL, "--xml", str(xml)], MARK, option)


def test_the_mark_takes_each_year_and_records_it_for_unmark(built):
    cfg, _fake, account = built
    xml = _landed(cfg)
    _exits(ExitCode.OK, _mark(xml))
    assert _took(account) == ["pl-1", "pl-2", "pl-3"]
    held = mark_record.MarkRecord(cfg).taken()
    assert sorted((e.playlist_id, e.name, e.by, e.how) for e in held.values()) == [
        ("pl-1", "Kompakt 2021", "label-sync-batch", mark_record.BY_LABEL),
        ("pl-2", "Kompakt 2022", "label-sync-batch", mark_record.BY_LABEL),
        ("pl-3", "Kompakt 2023", "label-sync-batch", mark_record.BY_LABEL),
    ]


def test_a_second_mark_plans_nothing_and_a_build_after_it_reuses_the_marked_years(built):
    cfg, fake, account = built
    xml = _landed(cfg)
    assert _mark(xml)[0] == int(ExitCode.OK)
    account.renamed.clear()
    done = _exits(ExitCode.OK, _mark(xml))
    assert done["outcome"] == "no_op" and account.renamed == []
    assert not _plan(cfg, fake, account).writes


def test_sync_unmark_takes_the_label_mark_off_again(built):
    cfg, fake, account = built
    assert _mark(_landed(cfg))[0] == int(ExitCode.OK)
    fake.account = [AccountPlaylist(playlist_id=pid, name=title, tracks=None)
                    for pid, title in account.titles.items()]
    account.renamed.clear()
    code, done = _two_acts(["sync", "unmark", "--pass", "label-sync-batch"], "sync.unmark.confirm")
    assert code == int(ExitCode.OK), done
    assert account.renamed == [], "a release writes nothing on the account (U242)"
    assert mark_record.MarkRecord(cfg).taken_ids() == frozenset()
    assert {item["action"] for item in done["data"]["items"]} == {"released"}


def test_a_mark_with_no_landed_file_refuses_before_anything(built):
    cfg, _fake, account = built
    missing = cfg.library.root / "landed" / "never-landed_inboxed.xml"
    _refused(["label", "mark", LABEL, "--xml", str(missing)], "sync-marks-blocked")
    assert account.renamed == []


def test_a_year_retitled_since_it_was_built_is_left_alone(built):
    cfg, _fake, account = built
    account.titles["pl-2"] = "Kompakt Classics"
    done = _exits(ExitCode.OK, _mark(_landed(cfg)))
    assert "pl-2" not in dict(account.renamed)
    assert _reasons(done)["pl-2"] == "retitled-since-built"


SOURCES = (
    Path(folders.__file__), Path(playlists_cli.__file__),
    Path(playlists_cli.__file__).with_name("mark_cli.py"),
)


@pytest.mark.parametrize("source", SOURCES, ids=lambda p: p.name)
def test_no_removal_shape_appears_in_the_label_folder_path(source):
    shapes = ("remove", "delete", "unheart", "unlike", "clear")
    tree = ast.parse(source.read_text(encoding="utf-8"))
    named = sorted({
        node.attr if isinstance(node, ast.Attribute) else node.name for node in ast.walk(tree)
        if (isinstance(node, ast.Attribute) and any(s in node.attr.lower() for s in shapes))
        or (isinstance(node, ast.FunctionDef) and any(s in node.name.lower() for s in shapes))
    })
    assert named == [], named


def _Named(item_id: str, name: str) -> SimpleNamespace:
    return SimpleNamespace(id=item_id, name=name)


class _Endpoint:
    """The folder endpoint as R-878 measured it: paged by a ``cursor``, ``WINDOW`` at most."""

    WINDOW = 20

    def __init__(self, client: _Client) -> None:
        self.client = client

    def request(self, method: str, path: str, params: dict | None = None,
                base_url: str | None = None) -> SimpleNamespace:
        params = dict(params or {})
        assert (method, path) == ("GET", "my-collection/playlists/folders")
        # THE ENDPOINT SERVES AND COUNTS EVERY KIND (R-887); the walk keeps one.
        assert "includeOnly" not in params
        kind = "FOLDER" if params["folderId"] == "root" else "PLAYLIST"
        held = [{"itemType": "FOLDER", "name": one.name, "data": {"id": one.id}}
                for one in (self.client.root if kind == "FOLDER" else ())]
        held += [
            {"itemType": "PLAYLIST", "data": {"uuid": pid, "title": self.client.titles[pid]}}
            for pid, folder in self.client.placed.items()
            if folder == params["folderId"]
        ]
        self.client.pages.append((kind, params["limit"], params.get("cursor")))
        start = int(params.get("cursor") or 0)
        window = held[start : start + min(params["limit"], self.WINDOW)]
        body: dict = {"items": window, "totalNumberOfItems": len(held)}
        if start + len(window) < len(held):
            body["cursor"] = str(start + len(window))
        return SimpleNamespace(json=lambda: body)


class _Folder:
    """The client's folder object as the adapter builds it: empty, then named."""

    def __init__(self, client: _Client) -> None:
        self.client = client
        self.session = client
        self.request = client.request
        self.playlist = SimpleNamespace(parse=lambda data: _Named(data["uuid"], data["title"]))
        self.id = None

    def move_items_to_folder(self, trns: list[str], folder: str | None = None) -> bool:
        self.client.moves.append((tuple(trns), folder))
        if self.client.move_fail:
            raise self.client.move_fail.pop(0)
        if not self.client.move_answer:
            return False
        for trn in trns:
            self.client.placed[trn] = folder
        return True


class _User:
    def __init__(self, client: _Client) -> None:
        self.client = client

    def create_folder(self, title: str, parent_id: str = "root") -> _Named:
        del parent_id
        self.client.folder_creates.append(title)
        if self.client.create_fail is not None:
            raise self.client.create_fail
        made = _Named(f"folder-{len(self.client.folder_creates)}", title)
        self.client.root.append(made)
        return made


class _Playlist:
    def __init__(self, members: list[str], skip: set[str]) -> None:
        self.members = members
        self.skip = skip
        self.adds: list[list[str]] = []
        self.num_tracks = len(members)

    def tracks(self, limit: int | None = None, offset: int = 0) -> list[_Named]:
        size = 100 if limit is None else limit
        return [_Named(one, one) for one in self.members[offset : offset + size]]

    def add(self, media_ids: list[str]) -> list[str]:
        self.adds.append(list(media_ids))
        fresh = [one for one in media_ids if one not in self.skip and one not in self.members]
        self.members.extend(fresh)
        self.num_tracks = len(self.members)
        return fresh


class _Client:
    def __init__(self) -> None:
        self.root: list[_Named] = []
        self.titles: dict[str, str] = {}
        self.placed: dict[str, str] = {}
        self.pages: list[tuple[str, int, int]] = []
        self.moves: list[tuple[tuple[str, ...], str | None]] = []
        self.move_fail: list[Exception] = []
        self.move_answer = True
        self.folder_creates: list[str] = []
        self.create_fail: Exception | None = None
        self.user = _User(self)
        self.lists: dict[str, _Playlist] = {}
        self.request = _Endpoint(self)
        self.config = SimpleNamespace(api_v2_location="https://api.invalid/v2/")

    def parse_folder(self, raw: dict) -> _Named:
        return _Named(raw["data"]["id"], raw["name"])

    def folder(self, folder_id: str | None = None) -> _Folder:
        assert folder_id is None, "the adapter asked the client's own folder lookup"
        return _Folder(self)

    def playlist(self, playlist_id: str) -> _Playlist:
        return self.lists[playlist_id]


def _adapter(client: _Client) -> tidal_account.TidalAccount:
    return tidal_account.TidalAccount(client, sleep=lambda seconds: None)


def test_the_root_folders_are_read_past_one_page():
    client = _Client()
    client.root = [_Named(f"f{index}", f"Label {index}") for index in range(120)]
    found = _adapter(client).folders()
    assert len(found) == 120 and found["f119"] == "Label 119"
    assert [page[2] for page in client.pages if page[0] == "FOLDER"] == [
        None, "20", "40", "60", "80", "100",
    ]


def test_a_folders_playlists_are_read_past_one_page_without_the_clients_lookup():
    client = _Client()
    for index in range(60):
        client.titles[f"p{index}"] = f"Label {1960 + index}"
        client.placed[f"p{index}"] = "f1"
    client.placed["elsewhere"] = "f2"
    client.titles["elsewhere"] = "Other"
    found = _adapter(client).folder_playlists("f1")
    assert len(found) == 60 and "elsewhere" not in found


def test_a_folder_create_is_never_retried_into_a_second_folder():
    client = _Client()
    client.create_fail = TimeoutError("the create timed out after it reached the provider")
    with pytest.raises(CratekitError):
        _adapter(client).create_folder(LABEL)
    assert client.folder_creates == [LABEL]


def test_a_created_folder_returns_the_identifier_the_provider_assigned():
    client = _Client()
    assert _adapter(client).create_folder(LABEL) == "folder-1"


def test_a_move_refused_once_is_retried_once_and_lands():
    client = _Client()
    client.move_fail = [TimeoutError("a dropped connection")]
    _adapter(client).move_to_folder("p1", "f1")
    assert client.placed["p1"] == "f1" and len(client.moves) == 2
    assert client.moves[-1] == (("p1",), "f1")


def test_a_move_the_client_answers_false_is_a_failure_not_a_quiet_return():
    client = _Client()
    client.move_answer = False
    with pytest.raises(CratekitError):
        _adapter(client).move_to_folder("p1", "f1")


def test_tracks_are_added_in_chunks_and_members_are_never_asked_again():
    client = _Client()
    client.lists["p1"] = _Playlist(["a0"], skip=set())
    wanted = tuple(f"a{index}" for index in range(250))
    held = _adapter(client).add_tracks("p1", wanted)
    assert held == wanted
    assert [len(chunk) for chunk in client.lists["p1"].adds] == [100, 100, 49]
    assert "a0" not in client.lists["p1"].adds[0]


def test_a_track_the_client_skips_is_read_again_and_left_out_of_the_answer():
    client = _Client()
    client.lists["p1"] = _Playlist([], skip={"b2"})
    assert _adapter(client).add_tracks("p1", ("b1", "b2", "b3")) == ("b1", "b3")


def test_the_client_library_still_offers_the_folder_calls_the_adapter_makes():
    """A rename upstream turns red here rather than at the provider."""
    import tidalapi.playlist
    import tidalapi.request
    import tidalapi.session
    import tidalapi.user
    assert callable(getattr(tidalapi.user.LoggedInUser, "create_folder", None))
    assert callable(getattr(tidalapi.playlist.Folder, "move_items_to_folder", None))
    # R-878: the folder walks reach past the listing methods to these.
    assert callable(getattr(tidalapi.session.Session, "parse_folder", None))
    assert callable(getattr(tidalapi.request.Requests, "request", None))
    # R-1016: both playlist walks parse with ``parse``, never ``parse_factory``.
    assert callable(getattr(tidalapi.playlist.Playlist, "parse", None))
    session = tidalapi.session.Session()
    handle = session.folder()
    assert handle.request is session.request
    assert handle.session.config.api_v2_location
    assert callable(handle.playlist.parse)
    user = tidalapi.user.LoggedInUser(session, 42)
    assert user.request is session.request
    assert callable(user.playlist.parse)


def test_a_year_the_batch_did_not_file_is_left_alone(built):
    cfg, _fake, account = built
    done = _exits(ExitCode.OK, _mark(_landed(cfg, years=("2023",))))
    assert _took(account) == ["pl-3"]
    assert _reasons(done)["pl-1"] == _reasons(done)["pl-2"] == "not-in-batch"


def test_a_batch_of_another_label_marks_nothing_and_reads_no_account(built):
    cfg, _fake, account = built
    calls = account._writes
    done = _exits(ExitCode.OK, _mark(_landed(cfg, label="Another Label")))
    assert done["outcome"] == "no_op" and account.renamed == []
    assert account._writes == calls


def test_a_label_folder_deleted_on_the_account_is_said_not_failed(built):
    cfg, _fake, account = built
    account.folder_names.clear()
    done = _exits(ExitCode.OK, _mark(_landed(cfg)))
    assert account.renamed == []
    assert {item.get("reason") for item in done["data"]["items"]} == {"not-listed"}


def test_a_mark_of_a_label_nobody_follows_says_so(kompakt):
    cfg, _fake, _account = kompakt
    xml = str(_landed(cfg))
    done = _exits(ExitCode.OK, _two_acts(["label", "mark", "Kompakd", "--xml", xml], MARK))
    assert [w["code"] for w in done["warnings"]] == ["label-playlists-not-followed"]


def test_a_mark_the_record_cannot_take_names_what_it_took_before(built, monkeypatch):
    cfg, _fake, account = built
    take = mark_record.MarkRecord.take
    written: list[str] = []
    def full(self, entries):
        if written:
            raise OSError(28, "No space left on device")
        written.extend(entry.playlist_id for entry in entries)
        return take(self, entries)
    monkeypatch.setattr(mark_record.MarkRecord, "take", full)
    failed = _exits(ExitCode.PRECONDITION, _mark(_landed(cfg)))
    assert failed["cause"]["reason"] == "sync-mark-record-unusable"
    assert failed["cause"]["detail"]["marked"] == ["pl-1"]
    assert failed["cause"]["detail"]["still_unmarked"] == ["pl-2", "pl-3"]
    assert account.renamed == []


def test_a_recorded_year_deleted_on_the_account_is_left_alone_not_refused(built):
    cfg, fake, account = built
    gone = ledger.label_shape(cfg, LABEL_ID).years["2022"].remote_id
    del account.placed[gone]
    def unreadable(playlist_id):
        if playlist_id == gone:
            raise refuse("unavailable-transient", "the provider has no such playlist")
        return tuple(account.playlists.get(playlist_id, ()))
    account.playlist_tracks = unreadable
    fake.releases["r2"] = ([FakeTrack("t3"), FakeTrack("t11")], 2022)
    planned = _plan(cfg, fake, account)
    (left,) = [step for step in planned.years if step.year == "2022"]
    assert left.action == folders.UNREADABLE and not left.writes


def test_a_catalogue_that_confirms_nothing_is_refused_not_shown_empty(installed, monkeypatch):
    labels.RegistryStore().add(LABEL)
    fake = _catalogue()
    fake.confirmed = frozenset()
    _cfg, _fake, account = _faked(monkeypatch, installed, fake)
    _refused(["label", "playlists", LABEL], "label-playlists-incomplete")
    assert account._writes == 0


def test_a_renamed_label_is_a_different_plan_and_its_approval_is_stale(kompakt):
    cfg, fake, account = kompakt
    first = _plan(cfg, fake, account)
    read = playlists_cli.read_catalogue(cfg, _entry(), fake)
    renamed = folders.LabelCatalogue(
        label_id=read.label_id, name="Kompakt Records", years=read.years)
    assert first.identity() != folders.plan(cfg, renamed, account).identity()


def test_each_chunk_is_recorded_as_it_lands(kompakt, monkeypatch):
    cfg, fake, account = kompakt
    fake.releases["r3"] = ([FakeTrack(f"c{index}") for index in range(150)], 2023)
    monkeypatch.setattr(folders, "CHUNK", 100)
    real = account.add_tracks
    calls: list[int] = []
    def second_chunk_fails(playlist_id, remote_ids):
        calls.append(len(remote_ids))
        if len(calls) == 4:
            raise RuntimeError("the provider dropped the connection")
        return real(playlist_id, remote_ids)
    account.add_tracks = second_chunk_fails
    code, _failed = _build()
    assert code == int(ExitCode.INTERNAL)
    added = ledger.label_shape(cfg, LABEL_ID).years["2023"].added
    assert len(added) == 100


def test_a_label_folder_deleted_on_the_account_is_made_again_and_recorded(built):
    cfg, fake, account = built
    (gone,) = account.folder_names
    account.folder_names.clear()
    account.placed.clear()
    planned = _plan(cfg, fake, account)
    assert (planned.folder_action, planned.stale_folder) == (folders.CREATE, gone)
    assert _build()[0] == int(ExitCode.OK)
    (made,) = account.folder_names
    assert made != gone
    assert ledger.label_shape(cfg, LABEL_ID).folder_id == made
    assert set(account.placed.values()) == {made}
    assert account.created.count("Kompakt 2021") == 1


def test_a_rejected_session_reading_a_recorded_year_is_raised_not_passed_over(built):
    cfg, fake, account = built
    gone = ledger.label_shape(cfg, LABEL_ID).years["2022"].remote_id
    del account.placed[gone]
    fake.releases["r2"] = ([FakeTrack("t3"), FakeTrack("t11")], 2022)
    def rejected(playlist_id):
        raise refuse("credential-missing", "the provider rejected the session")
    account.playlist_tracks = rejected
    with pytest.raises(CratekitError) as raised:
        _plan(cfg, fake, account)
    assert raised.value.cause.reason == "credential-missing"


def test_an_unrecorded_marked_year_in_the_folder_is_matched_by_its_marked_name(kompakt):
    cfg, fake, account = kompakt
    account.folder_names = {"f-hand": LABEL}
    marked = account.create_playlist("DOWNLOADED Kompakt 2022")
    account.move_to_folder(marked, "f-hand")
    account.created.clear()
    planned = _plan(cfg, fake, account)
    (year,) = [step for step in planned.years if step.year == "2022"]
    assert (year.action, year.remote_id) == (folders.ADOPT, marked)
    assert _build()[0] == int(ExitCode.OK)
    assert "Kompakt 2022" not in account.created


def test_the_sync_pass_hands_the_sweep_every_year_playlist_a_build_recorded(built, monkeypatch):
    from cratekit.sync import cli as sync_cli
    cfg, _fake, _account = built
    handed: list[frozenset[str]] = []
    class Stop(Exception):
        pass
    def plan(
        store, cfg_, found, *, handler_key, label_built=frozenset(), set_built=frozenset(),
        paired=frozenset(), released=frozenset(), mirrored=frozenset()):
        handed.append(label_built)
        raise Stop
    monkeypatch.setattr(sync_playlists, "plan", plan)
    with pytest.raises(Stop):
        sync_cli._plan_playlists(SimpleNamespace(handler_key="intake.playlist"), None)
    assert handed == [ledger.label_playlist_ids(cfg)] and len(handed[0]) == 3


def test_a_track_the_provider_will_not_play_is_never_planned(kompakt):
    cfg, fake, account = kompakt
    withdrawn = FakeTrack("t12")
    withdrawn.available = False
    fake.releases["r2"] = ([FakeTrack("t3"), withdrawn], 2022)
    (year,) = [step for step in _plan(cfg, fake, account).years if step.year == "2022"]
    assert year.add == ("t3",)


def test_a_second_mark_says_each_year_is_already_marked(built):
    cfg, _fake, _account = built
    xml = _landed(cfg)
    assert _mark(xml)[0] == int(ExitCode.OK)
    done = _exits(ExitCode.OK, _mark(xml))
    assert {item.get("reason") for item in done["data"]["items"]} == {"already-marked"}


def test_a_title_changed_between_the_plan_and_the_write_is_not_renamed(built):
    cfg, _fake, account = built
    argv = ["label", "mark", LABEL, "--xml", str(_landed(cfg))]
    refused = _exits(ExitCode.DECISION_REQUIRED, drive(argv))
    run_id = refused["run_id"]
    assert drive(["run", "decide", run_id, MARK, "apply", "--actor", "a-person"])[0] == 0
    real = account.folder_playlists
    reads: list[int] = []
    def retitled_after_the_plan(folder_id):
        reads.append(1)
        listed = real(folder_id)
        if len(reads) > 1:
            listed["pl-2"] = "Kompakt Live"
        return listed
    account.folder_playlists = retitled_after_the_plan
    done = _exits(ExitCode.OK, drive(["--run", run_id, *argv]))
    assert "pl-2" not in dict(account.renamed)
    assert [w["code"] for w in done["warnings"]] == ["label-mark-changed-since-plan"]


def test_an_empty_intake_file_is_no_proof_and_marks_nothing(built):
    cfg, _fake, account = built
    empty = _landed(cfg)
    empty.write_bytes(b"")
    _refused(["label", "mark", LABEL, "--xml", str(empty)], "sync-marks-blocked")
    assert account.renamed == []


def test_an_add_answered_with_nothing_is_read_again_and_not_reported_refused():
    client = _Client()
    playlist = _Playlist([], skip=set())
    real = playlist.add
    def answers_nothing(media_ids):
        real(media_ids)
        return []
    playlist.add = answers_nothing
    client.lists["p1"] = playlist
    assert _adapter(client).add_tracks("p1", ("c1", "c2")) == ("c1", "c2")


def test_a_track_not_known_to_have_landed_is_not_recorded_refused_and_a_rerun_settles_it(kompakt):
    """R-2941. The add landed, unsaid by the answer and by a read back from before it."""
    cfg, fake, account = kompakt
    account.unsaid = {"t5"}
    done = _exits(ExitCode.OK, _build())
    (said,) = done["warnings"]
    assert said["code"] == "label-playlists-tracks-unconfirmed"
    assert "whether 1 track(s) were added to 1 year playlist(s) is not known" in said["message"]
    recorded = ledger.label_shape(cfg, LABEL_ID).years["2023"]
    assert "t5" not in recorded.refused | recorded.added
    assert "t5" in account.playlists[recorded.remote_id]
    assert not _plan(cfg, fake, account).writes


def test_a_year_whose_read_back_fails_records_what_landed_and_stops(kompakt):
    """R-2982. The failure is still the refusal, and the plan after it adds nothing twice."""
    cfg, fake, account = kompakt
    account.unsaid = {"t5"}
    account.read_back_fails = provider_failure(ConnectionError("lost"), "open the playlist")
    code, stopped = _build()
    assert code != int(ExitCode.OK)
    message = stopped["cause"]["message"]
    assert "(lost)" in message and "whether 1 more track(s) were added is not known" in message
    assert "0 track(s) added" not in message
    recorded = ledger.label_shape(cfg, LABEL_ID).years["2023"]
    assert recorded.added and "t5" not in recorded.refused | recorded.added
    account.read_back_fails = None
    _exits(ExitCode.OK, _build())
    assert not _plan(cfg, fake, account).writes
