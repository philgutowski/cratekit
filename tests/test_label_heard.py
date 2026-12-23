"""U123: a label's dated playlist heard, merged into the year and removed."""

from __future__ import annotations

import ast
import json
from dataclasses import replace
from pathlib import Path

import pytest

from cratekit.cli import registry
from cratekit.core import config
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.label import dated, heard, heard_cli, playlists_cli, sync_cli
from cratekit.modules.outbound import ledger, tidal_account
from cratekit.modules.outbound.account import provider_failure
from tests.cli_drive import drive
from tests.label_fakes import FakeTrack
from tests.test_label_dated import _answer, _built, _plan, _record
from tests.test_label_playlists import LABEL, LABEL_ID, _entry, _exits, _years
from tests.test_label_playlists import kompakt as kompakt  # noqa: PLC0414 - fixture
from tests.test_label_workers import installed as installed  # noqa: PLC0414 - fixture
from tests.test_label_workers import one_parser as one_parser  # noqa: PLC0414 - fixture
from tests.test_outbound_order import _adapter
from tests.test_outbound_stale_count import Behind, BehindClient, lagged, said_stale

GATE = "label.heard.confirm"
DAY = "2026-10-09"
DATED = f"{LABEL} 2023 new {DAY}"
YEAR = f"{LABEL} 2023"
VERB = ["label", "heard", LABEL, "2023", DAY]


def _two_acts(argv: list[str], option: str = "apply") -> tuple[int, dict]:
    """R34's two acts on the explicit gate, then the run that carries them out."""
    refused = _exits(ExitCode.DECISION_REQUIRED, drive(argv))
    assert refused["cause"]["detail"]["gate"] == GATE
    assert refused["cause"]["detail"]["explicit"] is True
    run_id = refused["run_id"]
    _exits(ExitCode.OK, drive(["run", "decide", run_id, GATE, option, "--actor", "a-person"]))
    return drive(["--run", run_id, *argv])


def _made(cfg, fake, account, answers) -> str:
    """The years built, the answers recorded, and the dated playlist made by U117."""
    _built(cfg, fake, account)
    _record(cfg, answers)
    dated.apply(cfg, account, _plan(cfg, fake, account))
    (folder_id,) = account.folder_names
    return folder_id


def _on_dated(kompakt, *releases: str) -> tuple:
    cfg, fake, account = kompakt
    return cfg, fake, account, _made(cfg, fake, account, [_answer(list(releases), DAY)])


def _ids(account, folder_id: str) -> dict[str, str]:
    return {account.titles[pid]: pid for pid, held in account.placed.items() if held == folder_id}


def _heard(cfg) -> list[str]:
    return list(sync_cli.load_record(cfg)["labels"][LABEL_ID].get(heard.HEARD, []))


def _writes(account) -> tuple[int, int, int, int]:
    return len(account.chunks), len(account.taken), len(account.deleted), len(account.created)


def _state(cfg, account) -> tuple:
    return _writes(account), config.state_path("label_sync", cfg).read_bytes()


def _codes(envelope: dict) -> list[str]:
    return [one["code"] for one in envelope.get("warnings") or ()]


def test_the_verb_writes_only_the_account_behind_one_explicit_gate():
    entry = registry.entry("label.heard")
    assert entry.landed
    assert entry.writes == frozenset({"remote"})
    assert entry.destructive is True
    assert entry.module_id == "labels" and entry.feature_rows == (23,)
    (spec,) = entry.gates
    assert (spec.name, spec.options, spec.explicit) == (GATE, ("apply", "abort"), True)
    assert spec.digest_source == "plan"


def test_nothing_on_the_heard_path_reaches_rekordbox_a_grid_a_tempo_or_a_rating():
    """No rekordbox or tag writer, grid, tempo or rating; the guarded writer is banned with its
    parts (R-1890), since ``cratekit.core.rb_nodes`` does not start with its name."""
    from tests._split_modules import names_of
    banned = (*names_of("cratekit.core.rb_writer"), "cratekit.write", "cratekit.core.tags")
    for module in (heard, heard_cli):
        tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
        imported = {
            name
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom)
            for name in (node.module or "", *(f"{node.module or ''}.{a.name}" for a in node.names))
        } | {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
        assert not {one for one in imported if one.startswith(banned)}, (module.__name__, imported)
        names = {
            (node.attr if isinstance(node, ast.Attribute) else node.id).lower()
            for node in ast.walk(tree)
            if isinstance(node, (ast.Attribute, ast.Name))
        }
        assert not {one for one in names if any(s in one for s in ("grid", "bpm", "tempo", "rating"))}


def test_heard_writes_the_ids_merges_and_removes_and_a_second_run_is_a_no_op(kompakt):
    cfg, fake, account, folder_id = _on_dated(kompakt, "r3", "r4")
    dated_id = _ids(account, folder_id)[DATED]
    assert ledger.product_made(cfg, dated_id)
    envelope = _exits(ExitCode.OK, _two_acts(VERB))
    assert _heard(cfg) == ["r3", "r4"]
    assert DATED not in _ids(account, folder_id)
    assert account.deleted == [(dated_id, ("t4", "t5", "t6", "t7"))]
    assert _years(account, folder_id)[YEAR] == ["t4", "t5", "t6", "t7"]
    assert envelope["data"]["totals"]["applied"]["removed"] is True
    assert not ledger.product_made(cfg, dated_id), "the removed playlist is still vouched for"
    before = _state(cfg, account)
    again = _exits(ExitCode.OK, _two_acts(VERB))
    assert again["outcome"] == "no_op"
    assert again["data"]["totals"]["writes"] is False
    assert _state(cfg, account) == before


def test_the_merge_adds_only_what_the_year_lacks_and_never_a_duplicate(kompakt):
    cfg, fake, account, folder_id = _on_dated(kompakt, "r3", "r4")
    year_id = _ids(account, folder_id)[YEAR]
    # A person took two tracks off the year since it was built.
    account.playlists[year_id] = [one for one in account.playlists[year_id] if one not in ("t4", "t6")]
    code, refused = drive(VERB)
    (added,) = [one for one in refused["cause"]["detail"]["shown"]["items"] if one["action"] == "add"]
    assert (added["add"], added["already"]) == (2, 2)
    _exits(ExitCode.OK, _two_acts(VERB))
    held = _years(account, folder_id)[YEAR]
    assert held == ["t5", "t7", "t4", "t6"]
    assert account.chunks[-1] == (year_id, ("t4", "t6"))


def test_a_release_not_in_the_dated_playlist_is_refused_by_name(kompakt):
    cfg, fake, account = kompakt
    _made(cfg, fake, account, [_answer(["r3", "r4"], DAY), _answer(["r1"], DAY)])
    before = _state(cfg, account)
    code, refused = drive([*VERB, "--release", "r3", "--release", "r1"])
    assert code != int(ExitCode.OK)
    cause = refused["cause"]
    assert cause["reason"] == "label-heard-not-in-playlist"
    assert "r1" in cause["message"] and cause["detail"]["outside"] == ["r1"]
    assert cause["detail"]["releases"] == ["r3", "r4"]
    assert _state(cfg, account) == before


def test_some_releases_heard_take_their_tracks_off_and_the_last_removes_it(kompakt):
    cfg, fake, account, folder_id = _on_dated(kompakt, "r3", "r4")
    dated_id = _ids(account, folder_id)[DATED]
    _exits(ExitCode.OK, _two_acts([*VERB, "--release", "r3"]))
    assert _heard(cfg) == ["r3"]
    assert account.playlists[dated_id] == ["t6", "t7"]
    assert account.taken == [(dated_id, ("t4", "t5"))]
    assert account.deleted == []
    _exits(ExitCode.OK, _two_acts([*VERB, "--release", "r4"]))
    assert _heard(cfg) == ["r3", "r4"]
    assert account.deleted == [(dated_id, ("t6", "t7"))]
    assert _years(account, folder_id)[YEAR] == ["t4", "t5", "t6", "t7"]


def test_a_named_release_already_heard_is_said_and_writes_nothing(kompakt):
    cfg, fake, account, _ = _on_dated(kompakt, "r3", "r4")
    _two_acts([*VERB, "--release", "r3"])
    before = _writes(account)
    envelope = _exits(ExitCode.OK, _two_acts([*VERB, "--release", "r3"]))
    assert envelope["outcome"] == "no_op"
    assert _writes(account) == before
    actions = {one["id"]: one["action"] for one in envelope["data"]["items"] if one["kind"] == "release"}
    assert actions == {"r3": "already heard", "r4": "left unheard"}


def test_declined_nothing_is_written(kompakt):
    cfg, fake, account, _ = _on_dated(kompakt, "r3", "r4")
    before = _state(cfg, account)
    envelope = _exits(ExitCode.OK, _two_acts(VERB, option="abort"))
    assert envelope["outcome"] == "no_op"
    assert _state(cfg, account) == before


def test_no_dated_playlist_on_the_account_marks_heard_and_touches_nothing(kompakt):
    cfg, fake, account = kompakt
    _built(cfg, fake, account)
    _record(cfg, [_answer(["r3"], DAY)])
    before = _writes(account)
    envelope = _exits(ExitCode.OK, _two_acts(VERB))
    assert _heard(cfg) == ["r3"]
    assert _writes(account) == before
    (playlist,) = [one for one in envelope["data"]["items"] if one["kind"] == "playlist"]
    assert playlist["action"] == heard.ABSENT


def test_every_run_says_the_record_labels_tree_is_not_changed(kompakt):
    cfg, fake, account, _ = _on_dated(kompakt, "r3")
    code, refused = drive(VERB)
    assert refused["cause"]["detail"]["shown"]["rekordbox"] == heard.TREE_SAID
    code, envelope = _two_acts(VERB)
    assert heard_cli.TREE_UNCHANGED in _codes(envelope)
    code, again = _two_acts(VERB)
    assert heard_cli.TREE_UNCHANGED in _codes(again)


def test_a_dated_playlist_the_ledger_does_not_vouch_for_is_refused(kompakt):
    cfg, fake, account = kompakt
    _built(cfg, fake, account)
    (folder_id,) = account.folder_names
    # Made by a person with the dated name, so reused and never recorded.
    account.move_to_folder(account.create_playlist(DATED), folder_id)
    _record(cfg, [_answer(["r3"], DAY)])
    dated.apply(cfg, account, _plan(cfg, fake, account))
    before = _state(cfg, account)
    code, refused = drive(VERB)
    assert refused["cause"]["reason"] == "label-heard-not-product-made"
    assert _state(cfg, account) == before


def test_a_date_no_go_took_anything_on_is_refused(kompakt):
    cfg, fake, account, _ = _on_dated(kompakt, "r3")
    for argv in ([LABEL, "2023", "2026-10-08"], [LABEL, "2021", DAY]):
        assert drive(["label", "heard", *argv])[1]["cause"]["reason"] == "label-heard-no-releases"


@pytest.mark.parametrize(
    "argv", [[LABEL, "23", DAY], [LABEL, "2023", "2026-13-01"], [LABEL, "2023", "yesterday"]])
def test_a_year_or_date_that_is_not_one_is_refused(kompakt, argv):
    code, refused = drive(["label", "heard", *argv])
    assert refused["cause"]["reason"] == "label-heard-invalid"


def test_a_folder_with_no_year_playlist_refuses_when_there_is_something_to_add(kompakt):
    cfg, fake, account, folder_id = _on_dated(kompakt, "r3")
    year_id = _ids(account, folder_id)[YEAR]
    account.placed.pop(year_id)
    code, refused = drive(VERB)
    assert refused["cause"]["reason"] == "label-heard-no-year-playlist"
    assert account.deleted == []


def test_two_playlists_with_the_dated_name_refuse(kompakt):
    cfg, fake, account, folder_id = _on_dated(kompakt, "r3")
    account.move_to_folder(account.create_playlist(DATED), folder_id)
    code, refused = drive(VERB)
    assert refused["cause"]["reason"] == "label-heard-ambiguous"


def test_a_label_nobody_follows_is_a_plan_of_nothing_still_gated(installed):
    code, refused = drive(["label", "heard", "no-such-label", "2023", DAY])
    assert code == int(ExitCode.DECISION_REQUIRED)
    assert refused["cause"]["detail"]["gate"] == GATE


def test_a_track_the_year_will_not_take_keeps_the_dated_playlist(kompakt):
    cfg, fake, account, folder_id = _on_dated(kompakt, "r3")
    year_id = _ids(account, folder_id)[YEAR]
    account.playlists[year_id].remove("t4")
    account.unaddable.add("t4")
    envelope = _exits(ExitCode.OK, _two_acts(VERB))
    assert DATED in _ids(account, folder_id)
    assert account.deleted == []
    assert "label-heard-tracks-refused" in _codes(envelope)
    assert envelope["data"]["totals"]["applied"]["kept"] is True
    assert _heard(cfg) == ["r3"]


def test_a_removal_refused_part_way_names_the_adds_marks_nothing_and_a_resume_finishes(kompakt):
    cfg, fake, account, folder_id = _on_dated(kompakt, "r3")
    ids = _ids(account, folder_id)
    account.playlists[ids[YEAR]].remove("t5")
    account.fail_on = frozenset({ids[DATED]})
    code, refused = _two_acts(VERB)
    assert code != int(ExitCode.OK)
    assert "1 track(s) were added" in refused["cause"]["message"]
    assert "no release was marked heard" in refused["cause"]["message"]
    assert _heard(cfg) == []
    account.fail_on = frozenset()
    envelope = _exits(ExitCode.OK, _two_acts(VERB))
    assert envelope["data"]["totals"]["applied"]["added"] == 0
    assert account.deleted and account.deleted[-1][0] == ids[DATED]
    assert _heard(cfg) == ["r3"]


def test_the_releases_of_a_dated_playlist_are_the_dated_plans_own(kompakt):
    cfg, fake, account = kompakt
    _built(cfg, fake, account)
    _record(cfg, [_answer(["r1", "r3", "r6"], DAY), _answer(["r4"], "2026-10-08")])
    read = playlists_cli.read_catalogue(cfg, _entry(), fake)
    document = sync_cli.load_record(cfg)
    assert heard.releases_of(document, read, "2023", DAY) == ("r3",)
    assert heard.releases_of(document, read, "2021", DAY) == ("r1",)
    assert heard.releases_of(document, read, "2023", "2026-10-08") == ("r4",)
    names = {step.name for step in _plan(cfg, fake, account).steps}
    assert names == {f"{LABEL} 2021 new {DAY}", DATED, f"{LABEL} 2023 new 2026-10-08"}


def test_the_heard_list_is_added_to_never_replaced_and_kept_sorted(installed):
    record = {"labels": {LABEL_ID: {"asked": ["x"], heard.HEARD: ["r9"]}}, "answers": []}
    sync_cli.write_record(installed, {"version": sync_cli.RECORD_VERSION, **record})
    assert heard.record_heard(installed, LABEL_ID, ["r3", "r9"]) == 1
    held = sync_cli.load_record(installed)["labels"][LABEL_ID]
    assert held[heard.HEARD] == ["r3", "r9"] and held["asked"] == ["x"]
    assert heard.record_heard(installed, LABEL_ID, ["r3"]) == 0


def test_a_dated_playlist_made_by_the_dated_plan_is_vouched_for_and_one_reused_is_not(kompakt):
    cfg, fake, account, folder_id = _on_dated(kompakt, "r3")
    made = _ids(account, folder_id)[DATED]
    assert ledger.product_made(cfg, made)
    ledger.forget_label_dated(cfg, LABEL_ID, made)
    assert not ledger.product_made(cfg, made)


def test_an_adopted_year_still_wins_over_a_dated_entry_for_the_same_identifier(installed):
    ledger.reserve_label_year(installed, LABEL_ID, "2023", YEAR, lambda: "never", adopt="pl-9")
    assert ledger.reserve_label_dated(installed, LABEL_ID, DATED, lambda: "pl-9") == "pl-9"
    assert not ledger.product_made(installed, "pl-9")
    ledger.reserve_label_dated(installed, LABEL_ID, DATED, lambda: "pl-10")
    assert ledger.product_made(installed, "pl-10")


def test_a_dated_entry_that_is_not_a_name_to_an_identifier_is_not_vouched_for(installed):
    path = config.state_path("outbound_writes", installed)
    path.parent.mkdir(parents=True, exist_ok=True)
    labelled = {"kompakt": {"years": {}, "dated": {"a": "", "": "pl-3", "b": "pl-4"}}}
    path.write_text(json.dumps({"version": 1, "labels": labelled}), encoding="utf-8")
    assert not ledger.product_made(installed, "pl-3")
    assert ledger.product_made(installed, "pl-4")


def test_the_plan_refuses_through_the_engine_as_through_the_verb(kompakt):
    cfg, fake, account, _ = _on_dated(kompakt, "r3")
    read = playlists_cli.read_catalogue(cfg, _entry(), fake)
    with pytest.raises(CratekitError) as caught:
        heard.plan(cfg, read, account, sync_cli.load_record(cfg), year="2023", day=DAY, named=["r4"])
    assert caught.value.cause.reason == "label-heard-not-in-playlist"


class ObjectNotFound(Exception):
    """Named as the client's own not found, which the adapter reads by name."""


class _Gone:
    def __init__(self, client: _Client, playlist_id: str) -> None:
        self.client = client
        self.id = playlist_id

    def delete(self) -> bool:
        self.client.deletes.append(self.id)
        if self.client.answer:
            self.client.held.discard(self.id)
        return self.client.answer


class _Client:
    def __init__(self, held: set[str], *, answer: bool = True, stays: bool = False) -> None:
        self.held = set(held)
        self.answer = answer
        self.stays = stays
        self.deletes: list[str] = []
        self.opened: list[str] = []

    def playlist(self, playlist_id: str) -> _Gone:
        self.opened.append(playlist_id)
        if playlist_id not in self.held and not (self.stays and self.deletes):
            raise ObjectNotFound(playlist_id)
        return _Gone(self, playlist_id)


def _removed(client, cfg) -> None:
    tidal_account.TidalAccount(client, sleep=lambda seconds: None, cfg=cfg).remove_playlist("pl-1")


def _vouched(cfg, playlist_id: str) -> None:
    ledger.reserve_label_dated(cfg, LABEL_ID, DATED, lambda: playlist_id)


def test_the_adapter_refuses_a_playlist_the_ledger_does_not_vouch_for_unasked(installed):
    client = _Client({"pl-1"})
    adapter = tidal_account.TidalAccount(client, sleep=lambda seconds: None, cfg=installed)
    with pytest.raises(CratekitError) as caught:
        adapter.remove_playlist("pl-1")
    assert caught.value.cause.detail["problem"] == "not-product-made"
    assert client.opened == [] and client.deletes == []
    none = tidal_account.TidalAccount(client, sleep=lambda seconds: None)
    with pytest.raises(CratekitError):
        none.remove_playlist("pl-1")
    assert client.opened == []


def test_the_adapter_removes_a_vouched_playlist_and_reads_it_back_gone(installed):
    _vouched(installed, "pl-1")
    client = _Client({"pl-1"})
    _removed(client, installed)
    assert client.deletes == ["pl-1"]
    assert client.opened == ["pl-1", "pl-1"]


def test_a_playlist_already_gone_is_removed_with_no_delete(installed):
    _vouched(installed, "pl-1")
    client = _Client(set())
    _removed(client, installed)
    assert client.deletes == []


def test_a_delete_the_client_answers_false_is_a_failure(installed):
    _vouched(installed, "pl-1")
    client = _Client({"pl-1"}, answer=False)
    with pytest.raises(CratekitError):
        _removed(client, installed)
    assert client.deletes == ["pl-1"]


def test_a_playlist_still_served_after_its_delete_is_refused_not_reported_removed(installed):
    _vouched(installed, "pl-1")
    client = _Client({"pl-1"}, stays=True)
    with pytest.raises(CratekitError) as caught:
        _removed(client, installed)
    assert caught.value.cause.detail["problem"] == "read-back-differs"
    assert client.deletes == ["pl-1"]


class _NotOwned(_Client):
    """The client hands back a playlist it does not read as this account's."""

    def playlist(self, playlist_id: str) -> object:
        self.opened.append(playlist_id)
        return object()


def test_a_playlist_the_client_does_not_serve_as_owned_is_refused_in_words(installed):
    _vouched(installed, "pl-1")
    client = _NotOwned({"pl-1"})
    with pytest.raises(CratekitError) as caught:
        _removed(client, installed)
    assert caught.value.cause.detail["problem"] == "not-owned"
    assert client.deletes == []


def test_an_unreadable_ledger_refuses_a_dated_create_before_anything_exists(installed):
    path = config.state_path("outbound_writes", installed)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("not json", encoding="utf-8")
    def create() -> str:
        raise AssertionError("the playlist was created before the ledger was read")
    with pytest.raises(CratekitError) as caught:
        ledger.reserve_label_dated(installed, LABEL_ID, DATED, create)
    assert caught.value.cause.reason == "outbound-ledger-unusable"


def test_marking_heard_with_nothing_to_write_on_a_playlist_made_by_hand_is_not_refused(kompakt):
    cfg, fake, account = kompakt
    _built(cfg, fake, account)
    (folder_id,) = account.folder_names
    by_hand = account.create_playlist(DATED)
    account.move_to_folder(by_hand, folder_id)
    account.playlists[by_hand] = ["t6", "t7"]
    _record(cfg, [_answer(["r3", "r4"], DAY)])
    before = _writes(account)
    envelope = _exits(ExitCode.OK, _two_acts([*VERB, "--release", "r3"]))
    (playlist,) = [one for one in envelope["data"]["items"] if one["kind"] == "playlist"]
    assert playlist["action"] == heard.KEEP
    assert _writes(account) == before
    assert _heard(cfg) == ["r3"]


def test_a_dated_playlist_the_ledger_records_outside_the_folder_is_said(kompakt):
    cfg, fake, account = kompakt
    _built(cfg, fake, account)
    _record(cfg, [_answer(["r3"], DAY)])
    ledger.reserve_label_dated(cfg, LABEL_ID, DATED, lambda: "pl-at-root")
    code, refused = drive(VERB)
    (playlist,) = [one for one in refused["cause"]["detail"]["shown"]["items"] if one["kind"] == "playlist"]
    assert playlist["action"] == heard.ABSENT and playlist["id"] == "pl-at-root"
    assert "outside the folder" in playlist["why"]


def test_a_track_an_unheard_release_also_carries_stays_on_the_dated_playlist(kompakt):
    cfg, fake, account = kompakt
    tracks, year = fake.releases["r4"]
    fake.releases["r4"] = ([FakeTrack("t5"), *tracks], year)
    folder_id = _made(cfg, fake, account, [_answer(["r3", "r4"], DAY)])
    dated_id = _ids(account, folder_id)[DATED]
    assert account.playlists[dated_id] == ["t4", "t5", "t6", "t7"]
    _exits(ExitCode.OK, _two_acts([*VERB, "--release", "r3"]))
    assert account.taken == [(dated_id, ("t4",))]
    assert account.playlists[dated_id] == ["t5", "t6", "t7"]


def test_what_the_merge_adds_to_a_recorded_year_is_recorded_on_it(kompakt):
    cfg, fake, account, folder_id = _on_dated(kompakt, "r3")
    year_id = _ids(account, folder_id)[YEAR]
    account.playlists[year_id].remove("t4")
    shape = ledger.label_shape(cfg, LABEL_ID)
    ledger_path = config.state_path("outbound_writes", cfg)
    document = json.loads(ledger_path.read_text(encoding="utf-8"))
    document["labels"][LABEL_ID]["years"]["2023"]["added"].remove("t4")
    ledger_path.write_text(json.dumps(document), encoding="utf-8")
    assert "t4" not in ledger.label_shape(cfg, LABEL_ID).years["2023"].added
    assert shape.years["2023"].remote_id == year_id
    envelope = _exits(ExitCode.OK, _two_acts(VERB))
    assert envelope["data"]["totals"]["applied"]["added"] == 1
    assert "t4" in ledger.label_shape(cfg, LABEL_ID).years["2023"].added


def test_a_year_known_only_by_the_marks_prefixed_name_is_the_year(kompakt):
    cfg, fake, account, folder_id = _on_dated(kompakt, "r3")
    old_year = _ids(account, folder_id)[YEAR]
    account.placed.pop(old_year)
    marked = account.create_playlist(f"DOWNLOADED {YEAR}")
    account.move_to_folder(marked, folder_id)
    _exits(ExitCode.OK, _two_acts(VERB))
    assert account.playlists[marked] == ["t4", "t5"]


@pytest.mark.parametrize("which", [DATED, YEAR])
def test_a_playlist_served_stale_is_not_merged_and_nothing_is_written(
    kompakt, monkeypatch, which
):
    """R-2939. The dated playlist is removed after the merge, so a track not served would be lost."""
    cfg, fake, account, folder_id = _on_dated(kompakt, "r3", "r4")
    remote_id = _ids(account, folder_id)[which]
    account.playlists[remote_id] += ["t98", "t99"]
    members = len(account.playlists[remote_id])
    provider = lagged(cfg, monkeypatch, account, remote_id, served=members - 2)
    before = _state(cfg, account)
    refused = _exits(ExitCode.UPSTREAM_UNAVAILABLE, drive(VERB))["cause"]
    said_stale(refused, "run crate label heard again", declared=members, served=members - 2)
    assert which in refused["message"]
    assert _state(cfg, account) == before
    provider.served_first, provider.reads = None, 0
    planned = _exits(ExitCode.DECISION_REQUIRED, drive(VERB))
    assert planned["cause"]["detail"]["gate"] == GATE
    # One more than its own read, from past its start: the dated one goes on it, and
    # the year is what says the tracks are kept (R-2991).
    assert provider.reads == 2


def test_a_track_not_known_to_be_in_the_year_keeps_the_dated_playlist_until_a_rerun(kompakt):
    """R-2941. It is not called refused, and the rerun finds it there and removes the playlist."""
    _cfg, _fake, account, folder_id = _on_dated(kompakt, "r3")
    account.playlists[_ids(account, folder_id)[YEAR]].remove("t4")
    account.unsaid.add("t4")
    envelope = _exits(ExitCode.OK, _two_acts(VERB))
    assert DATED in _ids(account, folder_id) and account.deleted == []
    codes = _codes(envelope)
    assert "label-heard-tracks-unconfirmed" in codes and "label-heard-tracks-refused" not in codes
    again = _exits(ExitCode.OK, _two_acts(VERB))
    assert again["data"]["totals"]["applied"]["added"] == 0
    assert DATED not in _ids(account, folder_id)


@pytest.mark.parametrize("lacking", (("t4",), ("t4", "t5")), ids=("none-named", "one-named"))
def test_a_year_whose_read_back_fails_keeps_the_dated_playlist_and_marks_nothing_heard(kompakt, lacking):
    """R-2982. The refusal names the failure and what landed, and the rerun finds the rest there."""
    cfg, _fake, account, folder_id = _on_dated(kompakt, "r3")
    for one in lacking:
        account.playlists[_ids(account, folder_id)[YEAR]].remove(one)
    account.unsaid.add("t4")
    account.read_back_fails = provider_failure(ConnectionError("lost"), "open the playlist")
    recorded: list[tuple] = []
    record = ledger.record_label_tracks

    def recording(*args, added, refused):
        recorded.append((tuple(added), tuple(refused)))
        return record(*args, added=added, refused=refused)

    with pytest.MonkeyPatch.context() as patched:
        patched.setattr(ledger, "record_label_tracks", recording)
        code, stopped = _two_acts(VERB)
    message = stopped["cause"]["message"]
    assert code != int(ExitCode.OK) and "(lost)" in message
    assert f"before this failed {len(lacking) - 1} track(s) were added to the year" in message
    assert "whether 1 track(s) were added is not known" in message
    assert recorded == [(lacking[1:], ())]
    assert DATED in _ids(account, folder_id) and account.deleted == []
    account.read_back_fails = None
    _exits(ExitCode.OK, _two_acts(VERB))
    assert DATED not in _ids(account, folder_id)


def _hides(monkeypatch, account, remote_id: str, *hidden: str) -> list[str]:
    """The provider counts ``hidden`` on the playlist and lists it nowhere. Returns each read asked."""
    account.hidden[remote_id] = hidden
    asked: list[str] = []
    listing, tracks = account.playlist_listing, account.playlist_tracks

    def listed(one: str, **doubts):
        asked.append(one)
        return listing(one, **doubts)

    monkeypatch.setattr(account, "playlist_listing", listed)
    monkeypatch.setattr(
        account, "playlist_tracks",
        lambda one: tuple(t for t in tracks(one) if t not in account.hidden.get(one, ())),
    )
    return asked


def _playlist(items: list[dict]) -> dict:
    (one,) = [one for one in items if one["kind"] == "playlist" and one["name"] == DATED]
    return one


def _said(envelope: dict) -> str:
    (one,) = [w for w in envelope["warnings"] if w["code"] == heard_cli.NOT_LISTED]
    return one["message"]


def test_a_dated_playlist_counting_5_and_listing_4_is_merged_kept_and_the_count_said(
    kompakt, monkeypatch
):
    """R-2967. It was removed with the fifth track on it, and nothing named the track."""
    cfg, fake, account, folder_id = _on_dated(kompakt, "r3", "r4")
    ids = _ids(account, folder_id)
    account.playlists[ids[DATED]].append("t99")
    account.playlists[ids[YEAR]].remove("t6")
    _hides(monkeypatch, account, ids[DATED], "t99")
    shown = _exits(ExitCode.DECISION_REQUIRED, drive(VERB))["cause"]["detail"]["shown"]
    planned = _playlist(shown["items"])
    assert (planned["action"], planned["tracks"], planned["not listed"]) == (heard.KEEP, 4, 1)
    assert "counts 1 track(s)" in planned["why"] and "it is kept" in planned["why"]
    assert "counts 1 track(s)" in shown["not listed"]
    assert "the playlist stays on the account" in shown["not listed"]
    assert "a later run that lists it whole" in shown["not listed"]
    envelope = _exits(ExitCode.OK, _two_acts(VERB))
    assert _years(account, folder_id)[YEAR] == ["t4", "t5", "t7", "t6"]
    assert account.playlists[ids[DATED]] == ["t4", "t5", "t6", "t7", "t99"]
    assert account.deleted == [] and account.taken == []
    assert ledger.product_made(cfg, ids[DATED]), "the kept playlist is no longer vouched for"
    totals = envelope["data"]["totals"]
    assert totals["remove"] == 0
    assert (totals["applied"]["added"], totals["applied"]["removed"], totals["applied"]["kept"]) == (
        1, False, True)
    assert _said(envelope) == shown["not listed"]
    assert _heard(cfg) == ["r3", "r4"]
    before = _state(cfg, account)
    again = _exits(ExitCode.OK, _two_acts(VERB))
    assert again["outcome"] == "no_op" and "counts 1 track(s)" in _said(again)
    assert _state(cfg, account) == before, "a second run wrote again"
    account.hidden.clear()
    _exits(ExitCode.OK, _two_acts(VERB))
    assert account.deleted == [(ids[DATED], ("t4", "t5", "t6", "t7", "t99"))]
    assert _years(account, folder_id)[YEAR] == ["t4", "t5", "t7", "t6", "t99"]


def test_an_answer_given_over_one_count_is_not_carried_over_to_another(kompakt, monkeypatch):
    cfg, fake, account, folder_id = _on_dated(kompakt, "r3", "r4")
    dated_id = _ids(account, folder_id)[DATED]
    account.playlists[dated_id].append("t99")
    _hides(monkeypatch, account, dated_id, "t99")
    run_id = _exits(ExitCode.DECISION_REQUIRED, drive(VERB))["run_id"]
    _exits(ExitCode.OK, drive(["run", "decide", run_id, GATE, "apply", "--actor", "a-person"]))
    account.playlists[dated_id].append("t98")
    account.hidden[dated_id] = ("t98", "t99")
    before = _state(cfg, account)
    assert drive(["--run", run_id, *VERB])[1]["cause"]["reason"] == "decision-stale"
    assert _state(cfg, account) == before


def test_a_dated_playlist_counting_and_listing_5_is_removed_on_one_listing_of_each(
    kompakt, monkeypatch
):
    cfg, fake, account, folder_id = _on_dated(kompakt, "r3", "r4")
    ids = _ids(account, folder_id)
    account.playlists[ids[DATED]].append("t99")
    asked = _hides(monkeypatch, account, ids[DATED])
    shown = _exits(ExitCode.DECISION_REQUIRED, drive(VERB))["cause"]["detail"]["shown"]
    assert asked == [ids[DATED], ids[YEAR]]
    assert "not listed" not in shown and "not listed" not in _playlist(shown["items"])
    envelope = _exits(ExitCode.OK, _two_acts(VERB))
    assert account.deleted == [(ids[DATED], ("t4", "t5", "t6", "t7", "t99"))]
    assert _codes(envelope) == [heard_cli.TREE_UNCHANGED]
    assert envelope["data"]["totals"]["applied"]["kept"] is False


def test_a_year_that_lists_short_does_not_keep_a_dated_playlist_listed_whole(kompakt, monkeypatch):
    cfg, fake, account, folder_id = _on_dated(kompakt, "r3")
    ids = _ids(account, folder_id)
    account.playlists[ids[YEAR]].append("t99")
    _hides(monkeypatch, account, ids[YEAR], "t99")
    envelope = _exits(ExitCode.OK, _two_acts(VERB))
    assert account.deleted == [(ids[DATED], ("t4", "t5"))]
    assert heard_cli.NOT_LISTED not in _codes(envelope)


def test_the_last_named_release_keeps_a_dated_playlist_that_lists_short(kompakt, monkeypatch):
    cfg, fake, account, folder_id = _on_dated(kompakt, "r3", "r4")
    dated_id = _ids(account, folder_id)[DATED]
    account.playlists[dated_id].append("t99")
    _hides(monkeypatch, account, dated_id, "t99")
    first = _exits(ExitCode.OK, _two_acts([*VERB, "--release", "r3"]))
    assert account.playlists[dated_id] == ["t6", "t7", "t99"]
    assert "the playlist stays on the account" in _said(first)
    assert "a later run" not in _said(first), "a release is still unheard"
    assert first["data"]["totals"]["applied"]["kept"] is False
    last = _exits(ExitCode.OK, _two_acts([*VERB, "--release", "r4"]))
    assert last["data"]["totals"]["applied"]["kept"] is True
    assert account.playlists[dated_id] == ["t6", "t7", "t99"] and account.deleted == []


@pytest.mark.parametrize("listed", [True, False])
def test_a_short_playlist_with_nothing_to_put_in_the_year_is_kept(kompakt, monkeypatch, listed):
    """Every listed track pruned off the year, or none listed at all."""
    cfg, fake, account, folder_id = _on_dated(kompakt, "r3")
    ids = _ids(account, folder_id)
    account.playlists[ids[DATED]].append("t99")
    _hides(monkeypatch, account, ids[DATED], *(("t99",) if listed else ("t4", "t5", "t99")))
    if listed:
        path = config.state_path("outbound_writes", cfg)
        document = json.loads(path.read_text(encoding="utf-8"))
        document["labels"][LABEL_ID]["years"]["2023"]["pruned"] = ["t4", "t5"]
        path.write_text(json.dumps(document), encoding="utf-8")
        assert set(ledger.label_shape(cfg, LABEL_ID).years["2023"].pruned) == {"t4", "t5"}
    envelope = _exits(ExitCode.OK, _two_acts(VERB))
    assert account.deleted == [] and envelope["data"]["totals"]["applied"]["kept"] is True
    assert f"counts {1 if listed else 3} track(s)" in _said(envelope)


@pytest.mark.parametrize("declared", [None, 1])
def test_a_dated_playlist_whose_count_cannot_be_held_to_is_kept(kompakt, monkeypatch, declared):
    """No count, or one below what it lists: a stale count could hide a track not listed."""
    cfg, fake, account, folder_id = _on_dated(kompakt, "r3")
    dated_id, listing = _ids(account, folder_id)[DATED], account.playlist_listing
    monkeypatch.setattr(
        account, "playlist_listing",
        lambda one, **_doubts: (
            replace(listing(one), declared=declared) if one == dated_id else listing(one)
        ),
    )
    envelope = _exits(ExitCode.OK, _two_acts(VERB))
    assert account.deleted == []
    assert "gives no track count" in _said(envelope) and "below the 2 it lists" in _said(envelope)
    assert "not listed" not in _playlist(envelope["data"]["items"])


def test_a_short_playlist_the_ledger_does_not_vouch_for_is_refused(kompakt, monkeypatch):
    cfg, fake, account = kompakt
    _built(cfg, fake, account)
    (folder_id,) = account.folder_names
    by_hand = account.create_playlist(DATED)
    account.move_to_folder(by_hand, folder_id)
    account.playlists[by_hand] = ["t4", "t99"]
    _hides(monkeypatch, account, by_hand, "t99")
    _record(cfg, [_answer(["r3"], DAY)])
    before = _state(cfg, account)
    assert drive(VERB)[1]["cause"]["reason"] == "label-heard-not-product-made"
    assert _state(cfg, account) == before


def test_the_adapters_own_short_listing_keeps_the_playlist(kompakt, installed, monkeypatch):
    """The count as the real adapter reads it: a track holding its place and never listed."""
    cfg, fake, account, folder_id = _on_dated(kompakt, "r3", "r4")
    dated_id = _ids(account, folder_id)[DATED]
    provider = Behind([*account.playlists[dated_id], "t99"])
    provider.hidden = {"t99"}
    adapter = _adapter(installed, provider, client=BehindClient)
    listing, tracks = account.playlist_listing, account.playlist_tracks
    monkeypatch.setattr(
        account, "playlist_listing",
        lambda one, **doubts: (
            adapter.playlist_listing("mine", **doubts) if one == dated_id else listing(one)
        ),
    )
    monkeypatch.setattr(
        account, "playlist_tracks",
        lambda one: adapter.playlist_tracks("mine") if one == dated_id else tracks(one),
    )
    envelope = _exits(ExitCode.OK, _two_acts(VERB))
    planned = _playlist(envelope["data"]["items"])
    assert (planned["action"], planned["tracks"], planned["not listed"]) == (heard.KEEP, 4, 1)
    assert account.deleted == []
