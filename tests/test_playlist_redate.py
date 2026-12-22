"""U1097: ``crate playlist redate`` renames the playlists Cratekit dated before U1091.

On a disposable database with the intake tree cut over, a fake account and a
real job store and ledger. The old forms are read back by rebuilding them, so
the pure readers are held first; the verb is then driven through its gates.
"""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pytest

from cratekit.cli import registry
from cratekit.core import jobs, rb_versions, rb_writer, session
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.export import set_common
from cratekit.intake import batch_name, ingest, redate, redate_cli, set_playlist
from cratekit.modules.outbound import account as account_module
from cratekit.modules.outbound import ledger
from cratekit.sync import mark_record
from tests import cutover_fixtures, outbound_fakes
from tests.cli_drive import drive
from tests.test_inbox_rotate import DECLARED, _cut_over_intake, _handle, _node
from tests.test_inbox_rotate import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_inbox_rotate import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_inbox_rotate import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_inbox_rotate import machine as machine  # noqa: PLC0414
from tests.test_rehearsal_version_record import accept_off_pin, assert_refused_as_live
from tests.test_u129_set_account_playlist import _succeeded_set_job

VERB = ["playlist", "redate"]
APPROVE = redate_cli.APPROVE_GATE
ACCOUNT = redate_cli.ACCOUNT_GATE
#: The set every set test lands: the page ``_succeeded_set_job`` freezes, posted 3 May 2026.
OLD_SET = "5_03_26 Probe Friday Night Mix 5-26"
NEW_SET = "5_03_26 Probe Friday Night Mix may 26"


# The readers of the old forms, pure


@pytest.mark.parametrize(
    ("name", "base", "count"),
    [
        ("Name 2026-10-27", "Name oct 26", 1),
        ("Name 2026-10-27 2", "Name oct 26", 2),
        ("Name 2026-10-27 12", "Name oct 26", 12),
        # The account's own date stays part of its name; only the appended one moves.
        ("Lisa_10_27_26 2026-10-27", "Lisa_10_27_26 oct 26", 1),
        ("Mix 2026-09-30 2026-10-27", "Mix 2026-09-30 oct 26", 1),
        ("Deep 2 2026-01-05", "Deep 2 jan 26", 1),
    ],
)
def test_an_inbox_name_made_before_u1091_reads_back_its_new_form(name, base, count):
    old = batch_name.old_inbox_form(name)
    assert old is not None and (old.kind, old.base, old.count) == ("inbox", base, count)
    assert batch_name.numbered(old.base, old.count) == (base if count == 1 else f"{base} {count}")
    assert batch_name.old_set_form(name) is None


@pytest.mark.parametrize(
    "name",
    [
        "Name oct 26", "Name oct 26 2", "2026-10-27", " 2026-10-27", "Name 20261027",
        "Name 2026-W43-2", "Name 2026-10-27 02", "Name 2026-10-27 1", "Name 2026-13-01",
        "2026-10-03 Tidal playlists", "Name 2026-10-27 ", "Name 2026-10-27 ٢",
    ],
)
def test_nothing_but_cratekits_exact_inbox_form_reads_as_one(name):
    assert batch_name.old_inbox_form(name) is None


def test_a_set_name_made_before_u1091_reads_back_its_new_form():
    old = batch_name.old_set_form("3_25_26 Public Service NYC Live at Signal 2-26")
    assert old is not None
    assert (old.kind, old.base, old.day) == (
        "set", "3_25_26 Public Service NYC Live at Signal feb 26", date(2026, 3, 25),
    )
    assert batch_name.old_set_form(OLD_SET).base == NEW_SET
    assert batch_name.old_inbox_form(OLD_SET) is None


@pytest.mark.parametrize(
    "name",
    [
        NEW_SET, "5_03_26 Probe 5-26", "5_03_26  Friday 5-26", "05_03_26 Probe Friday 5-26",
        "5_3_26 Probe Friday 5-26", "13_03_26 Probe Friday 5-26", "5_03_26 Probe Friday 13-26",
        "5_03_26 Probe Friday 05-26", "5_32_26 Probe Friday 5-26", "Probe Friday 5-26",
    ],
)
def test_nothing_but_cratekits_exact_set_form_reads_as_one(name):
    assert batch_name.old_set_form(name) is None


def _tables(playlists, *, content=None, memberships=None) -> rb_writer.NodeTables:
    return rb_writer.NodeTables(
        content or {"c1": "x"}, playlists, memberships or {"m1": ("m1", "p1")},
        ("ID", "Name", "ParentID", "updated_at", "Seq"), ("ID", "PlaylistID"),
    )


def test_the_confinement_explains_a_rename_and_nothing_else():
    before = _tables({"p1": ("p1", "A 2026-10-27", "r", "t0", 1), "p2": ("p2", "B", "r", "t0", 2)})
    after = _tables({"p1": ("p1", "A oct 26", "r", "t1", 1), "p2": ("p2", "B", "r", "t0", 2)})
    assert redate.rename_violations(before, after, {"p1": "A oct 26"}) == []
    # Not made, a stray column, an unplanned row, a track or a membership touched.
    assert redate.rename_violations(before, before, {"p1": "A oct 26"})
    moved = _tables({"p1": ("p1", "A oct 26", "x", "t1", 1), "p2": ("p2", "B", "r", "t0", 2)})
    assert "ParentID" in " ".join(redate.rename_violations(before, moved, {"p1": "A oct 26"}))
    other = _tables({"p1": ("p1", "A oct 26", "r", "t1", 1), "p2": ("p2", "C", "r", "t0", 2)})
    assert redate.rename_violations(before, other, {"p1": "A oct 26"})
    content = _tables(dict(after.playlists), content={"c1": "y"})
    assert redate.rename_violations(before, content, {"p1": "A oct 26"})
    member = _tables(dict(after.playlists), memberships={"m1": ("m1", "p2")})
    assert redate.rename_violations(before, member, {"p1": "A oct 26"})
    grown = _tables({**after.playlists, "p3": ("p3", "D", "r", "t0", 3)})
    assert redate.rename_violations(before, grown, {"p1": "A oct 26"})


def test_the_verb_declares_two_explicit_gates_and_writes_only_the_tree():
    entry = registry.entry("playlist.redate")
    gates = {one.name: one for one in entry.gates}
    for name in (APPROVE, ACCOUNT):
        assert (gates[name].explicit, gates[name].digest_source) == (True, "plan")
    assert entry.writes == frozenset({"db_tree"})
    assert not entry.destructive


# The verb, on a disposable database


@pytest.fixture
def library(acknowledged):
    """The acknowledged machine with INBOX cut over and an INSPIRATION folder. (cfg, ids)."""
    cfg = acknowledged
    inbox = _cut_over_intake(cfg)
    inspiration = cutover_fixtures.add_folder(cfg, DECLARED.inspiration.display)
    elsewhere = cutover_fixtures.add_folder(cfg, "Crates")
    return cfg, SimpleNamespace(inbox=inbox, inspiration=inspiration, elsewhere=elsewhere)


@pytest.fixture
def remote(monkeypatch):
    fake = outbound_fakes.FakeAccount({})
    monkeypatch.setattr(account_module, "resolve", outbound_fakes.account_factory(fake))
    return fake


def _names(cfg) -> dict[str, str]:
    with _handle(cfg) as handle:
        return {
            str(row.ID): str(row.Name)
            for row in handle.get_playlist()
            if not rb_writer.node_removed(row)
        }


def _decided(run_id: str, gate: str, option: str = "approve") -> None:
    code, said = drive(["run", "decide", run_id, gate, option, "--actor", "a-person"])
    assert code == int(ExitCode.OK), said


def _redate(*args: str, answers=("approve", "approve")):
    """Drive the verb through each gate it asks, answering in turn; the last code and envelope."""
    run_id = None
    answered = iter(answers)
    for _ in range(4):
        resume = ["--run", run_id] if run_id else []
        code, envelope = drive([*resume, *VERB, *args])
        if code != int(ExitCode.DECISION_REQUIRED):
            return code, envelope
        run_id = envelope["run_id"]
        _decided(run_id, envelope["cause"]["detail"]["gate"], next(answered))
    raise AssertionError("the verb kept asking")


def _rehearsed(*args: str) -> dict:
    code, envelope = drive([*VERB, *args, "--rehearse"])
    assert code == int(ExitCode.OK), envelope
    return envelope


def _codes(envelope) -> set[str]:
    return {one["code"] for one in envelope.get("warnings") or ()}


def _items(envelope, action: str) -> dict[str, str]:
    return {one["name"]: one["to"] for one in envelope["data"]["items"] if one["action"] == action}


def _frozen(job_id: str) -> str:
    with jobs.open_store() as store:
        return set_playlist.frozen_name(jobs.get(store, job_id))


def test_inbox_names_take_the_month_word_numbered_oldest_first_and_elsewhere_is_left(library):
    cfg, ids = library
    made = {
        name: _node(cfg, name, under=ids.inbox)
        for name in (
            "Name 2026-10-27", "Name 2026-10-27 2", "Mix 2026-10-27", "Mix 2026-10-03",
            "Lisa_10_27_26 2026-10-27", "Deep 2026-10-05", "Deep oct 26", "2026-10-03 Set",
        )
    }
    away = _node(cfg, "Mix 2026-10-27", under=ids.elsewhere)
    before = _names(cfg)
    with _handle(cfg) as handle:
        tables = rb_writer.node_tables(handle)

    # REFUSED UNREHEARSED, whoever answers: every rename changes a row that existed.
    code, refused = _redate()
    assert refused["cause"]["reason"] == "rehearsal-required", refused
    assert "crate playlist redate --rehearse" in refused["cause"]["message"]
    assert _names(cfg) == before

    rehearsed = _rehearsed()
    assert rehearsed["data"]["totals"]["rehearsal"]["renamed"] == 6
    assert redate_cli.REHEARSED in _codes(rehearsed)
    assert _names(cfg) == before, "a rehearsal writes nothing live"

    code, done = _redate()
    assert code == int(ExitCode.OK), done
    after = _names(cfg)
    assert after[made["Name 2026-10-27"]] == "Name oct 26"
    assert after[made["Name 2026-10-27 2"]] == "Name oct 26 2"
    assert after[made["Mix 2026-10-03"]] == "Mix oct 26"
    assert after[made["Mix 2026-10-27"]] == "Mix oct 26 2"
    assert after[made["Lisa_10_27_26 2026-10-27"]] == "Lisa_10_27_26 oct 26"
    # A new name INBOX already holds is numbered, never merged.
    assert after[made["Deep 2026-10-05"]] == "Deep oct 26 2"
    assert after[made["Deep oct 26"]] == "Deep oct 26"
    assert after[made["2026-10-03 Set"]] == "2026-10-03 Set"
    assert after[away] == "Mix 2026-10-27"
    assert _items(done, redate.ELSEWHERE) == {"Mix 2026-10-27": ""}
    assert done["data"]["totals"]["renamed"] == 6
    # NO TRACK, MEMBERSHIP OR FIELD BUT A NAME MOVED.
    with _handle(cfg) as handle:
        now = rb_writer.node_tables(handle)
    assert now.content == tables.content and now.memberships == tables.memberships

    # A SECOND RUN RENAMES NOTHING, AND ASKS NOTHING.
    code, again = drive(VERB)
    assert code == int(ExitCode.OK), again
    assert again["outcome"] == "no_op"
    assert redate_cli.NOTHING in _codes(again)
    assert _items(again, redate.RENAME) == {}
    assert _names(cfg) == after


def test_an_inbox_name_a_record_finds_by_name_is_held(library):
    cfg, ids = library
    bridged = _node(cfg, "Old 2026-10-01", under=ids.inbox)
    record = session.open_session(cfg, workflow=ingest.INTAKE_WORKFLOW, sources=("library",))
    record.detail[ingest.INBOX_PLAYLISTS_KEY] = [{"name": "Old 2026-10-01"}]
    record.state = session.SessionState.CLOSED
    session.write_record(record, cfg)
    code, envelope = drive(VERB)
    assert code == int(ExitCode.OK), envelope
    assert envelope["outcome"] == "no_op"
    assert _items(envelope, redate.REFERENCED) == {"Old 2026-10-01": ""}
    assert redate_cli.HELD in _codes(envelope)
    assert _names(cfg)[bridged] == "Old 2026-10-01"


def test_with_no_acknowledgment_the_verb_refuses_before_the_gate(machine):
    _cut_over_intake(machine)
    code, envelope = drive(VERB)
    assert code != int(ExitCode.OK)
    assert code != int(ExitCode.DECISION_REQUIRED)
    assert "acknowledg" in envelope["cause"]["message"]


def _set_library(cfg, ids, *, frozen: str | None = OLD_SET):
    """The set's INSPIRATION and INBOX playlists in the old form, and its job frozen as given."""
    kept = _node(cfg, OLD_SET, under=ids.inspiration)
    inbox = _node(cfg, OLD_SET, under=ids.inbox)
    job = _succeeded_set_job(cfg, frozen)
    return kept, inbox, job


def test_a_set_and_its_frozen_job_move_together_and_its_lookups_find_the_new_name(library):
    cfg, ids = library
    kept, inbox, job = _set_library(cfg, ids)
    _rehearsed()
    code, done = _redate()
    assert code == int(ExitCode.OK), done
    after = _names(cfg)
    assert after[kept] == after[inbox] == NEW_SET
    assert _frozen(job.job_id) == NEW_SET
    assert done["data"]["totals"]["refrozen"] == 1
    with jobs.open_store() as store:
        moved = jobs.get(store, job.job_id)
    # Every reader that finds the set by its job finds the renamed playlist.
    assert set_common.names_for_job(moved)[0] == NEW_SET
    held = {after[kept]}
    assert set_playlist.name_found(moved, None, held.__contains__) == NEW_SET
    assert drive(VERB)[1]["outcome"] == "no_op"


def test_a_set_its_job_recomputes_is_renamed_and_found_under_the_new_form_first(library):
    cfg, ids = library
    kept, _inbox, job = _set_library(cfg, ids, frozen=None)
    _rehearsed()
    code, done = _redate()
    assert code == int(ExitCode.OK), done
    assert _names(cfg)[kept] == NEW_SET
    assert NEW_SET in set_common.names_for_job(job)
    assert done["data"]["totals"]["refrozen"] == 0


def test_a_set_whose_new_name_is_taken_and_its_job_recomputes_it_is_held(library):
    cfg, ids = library
    kept, _inbox, _job = _set_library(cfg, ids, frozen=None)
    _node(cfg, NEW_SET, under=ids.inspiration)
    code, envelope = drive(VERB)
    assert envelope["outcome"] == "no_op", envelope
    assert _items(envelope, redate.REFERENCED) == {OLD_SET: ""}
    assert _names(cfg)[kept] == OLD_SET


def _recorded(cfg, fake, name: str = set_common.set_name(OLD_SET)) -> str:
    return ledger.reserve_set_playlist(cfg, name, "2026", lambda: fake.create_playlist(name))[0]


def test_a_set_the_ledger_records_waits_for_account_then_all_four_move(library, remote):
    cfg, ids = library
    kept, inbox, job = _set_library(cfg, ids)
    remote_id = _recorded(cfg, remote)

    # WITHOUT --account the set is held whole: the ledger would lose its playlist.
    code, held = drive(VERB)
    assert held["outcome"] == "no_op", held
    assert set(_items(held, redate.REFERENCED)) == {OLD_SET}
    assert "--account" in " ".join(one["why"] for one in held["data"]["items"])
    assert _frozen(job.job_id) == OLD_SET

    _rehearsed("--account")
    code, done = _redate("--account")
    assert code == int(ExitCode.OK), done
    assert _names(cfg)[kept] == _names(cfg)[inbox] == NEW_SET
    assert remote.renamed == [(remote_id, NEW_SET)]
    assert ledger.set_playlist(cfg, NEW_SET).remote_id == remote_id
    assert ledger.set_playlist(cfg, OLD_SET) is None
    assert _frozen(job.job_id) == NEW_SET
    totals = done["data"]["totals"]
    assert (totals["renamed"], totals["account_renamed"], totals["refrozen"]) == (2, 1, 1)
    assert drive([*VERB, "--account"])[1]["outcome"] == "no_op"


def test_an_abort_at_the_account_gate_writes_nothing_anywhere(library, remote):
    cfg, ids = library
    kept, _inbox, job = _set_library(cfg, ids)
    _recorded(cfg, remote)
    _rehearsed("--account")
    code, envelope = _redate("--account", answers=("approve", "abort"))
    assert envelope["outcome"] == "no_op", envelope
    assert _names(cfg)[kept] == OLD_SET
    assert remote.renamed == [] and _frozen(job.job_id) == OLD_SET


def test_an_account_that_cannot_retitle_stops_the_run_and_a_rerun_finishes_it(library, remote):
    cfg, ids = library
    kept, _inbox, job = _set_library(cfg, ids)
    remote_id = _recorded(cfg, remote)
    # The provider's refusal, as a playlist the account cannot edit answers (no editor).
    remote.fail_on, remote.provider_error = {remote_id}, True
    _rehearsed("--account")
    code, failed = _redate("--account")
    assert code != int(ExitCode.OK), failed
    assert failed["cause"]["reason"] == "unavailable-transient"
    assert "renamed in rekordbox" in failed["cause"]["message"]
    assert "crate playlist redate --account again" in " ".join(
        failed["cause"]["remediation"]["steps"]
    )
    # The account refused: its record and the job are left for the rerun to find.
    assert _names(cfg)[kept] == NEW_SET
    assert ledger.set_playlist(cfg, set_common.set_name(OLD_SET)).remote_id == remote_id
    assert _frozen(job.job_id) == OLD_SET

    remote.fail_on = set()
    code, done = _redate("--account")
    assert code == int(ExitCode.OK), done
    assert remote.renamed[-1] == (remote_id, NEW_SET)
    assert _frozen(job.job_id) == NEW_SET


def test_an_account_playlist_the_product_did_not_make_is_never_renamed(library, remote, monkeypatch):
    cfg, ids = library
    _set_library(cfg, ids)
    remote_id = _recorded(cfg, remote)
    monkeypatch.setattr(ledger, "product_made", lambda _cfg, one: one != remote_id)
    code, envelope = drive([*VERB, "--account"])
    assert envelope["outcome"] == "no_op", envelope
    account = envelope["data"]["totals"]["account"]
    assert [one["action"] for one in account["items"]] == [redate.REFERENCED]
    assert remote.renamed == []


def test_a_set_whose_job_has_not_finished_is_held(library):
    cfg, ids = library
    kept = _node(cfg, OLD_SET, under=ids.inspiration)
    job = _succeeded_set_job(cfg, OLD_SET)
    with jobs.open_store() as store, store.immediate() as conn:
        conn.execute("UPDATE jobs SET state = ? WHERE job_id = ?", ("running", job.job_id))
    code, envelope = drive(VERB)
    assert envelope["outcome"] == "no_op", envelope
    held = [one for one in envelope["data"]["items"] if one["action"] == redate.REFERENCED]
    assert [one["name"] for one in held] == [OLD_SET]
    assert "has not finished" in held[0]["why"]
    assert _names(cfg)[kept] == OLD_SET


def test_an_account_playlist_still_carrying_an_archive_mark_is_held(library, remote):
    cfg, ids = library
    _set_library(cfg, ids)
    remote_id = _recorded(cfg, remote)
    mark_record.MarkRecord(cfg).record_marked(
        "set-pass", {remote_id: (set_common.set_name(OLD_SET), f"DOWNLOADED {OLD_SET}")}
    )
    code, envelope = drive([*VERB, "--account"])
    assert envelope["outcome"] == "no_op", envelope
    account = envelope["data"]["totals"]["account"]["items"]
    assert [one["action"] for one in account] == [redate.REFERENCED]
    assert "archive pass's mark" in account[0]["why"]
    assert remote.renamed == []


def test_a_new_set_name_another_job_froze_is_numbered_and_the_old_job_follows(library):
    cfg, ids = library
    kept, _inbox, job = _set_library(cfg, ids)
    # The same set queued again after U1091, frozen under the new form.
    _succeeded_set_job(cfg, NEW_SET)
    _rehearsed()
    code, done = _redate()
    assert code == int(ExitCode.OK), done
    assert _names(cfg)[kept] == f"{NEW_SET} 2"
    assert _frozen(job.job_id) == f"{NEW_SET} 2"


def test_a_rerun_refreezes_a_job_its_renamed_playlists_left_behind(library):
    """A rename that landed with its refreeze lost: the job alone is moved, nothing renamed."""
    cfg, ids = library
    kept, inbox, job = _set_library(cfg, ids)
    with _handle(cfg) as handle:
        for one in (kept, inbox):
            handle.get_playlist(ID=one).Name = NEW_SET
        handle.session.commit()
    code, done = _redate()
    assert code == int(ExitCode.OK), done
    assert done["data"]["totals"]["renamed"] == 0
    assert _frozen(job.job_id) == NEW_SET
    assert drive(VERB)[1]["outcome"] == "no_op"


def _planned_now(cfg):
    from cratekit.core import tree_registry

    with _handle(cfg, require_closed=False, check_app_version=False) as handle:
        return redate.plan(cfg, handle, declared=DECLARED, registry=tree_registry.read(cfg))


def _write(cfg, planned):
    from cratekit.core import analysis_store

    with _handle(cfg, require_closed=True) as handle:
        return redate.write(
            cfg, handle, planned, analysis_roots=analysis_store.watch_roots(cfg)
        )


@pytest.mark.parametrize("change", ["renamed", "moved", "removed"])
def test_a_playlist_changed_after_the_plan_refuses_the_write_stale(library, change):
    cfg, ids = library
    made = _node(cfg, "Name 2026-10-27", under=ids.inbox)
    other = _node(cfg, "Mix 2026-10-27", under=ids.inbox)
    planned = _planned_now(cfg)
    with _handle(cfg) as handle:
        row = handle.get_playlist(ID=made)
        if change == "renamed":
            row.Name = "Renamed by hand"
        elif change == "moved":
            row.ParentID = ids.elsewhere
        else:
            row.rb_local_deleted = 1
        handle.session.commit()
    with pytest.raises(CratekitError) as caught:
        _write(cfg, planned)
    assert caught.value.cause.reason == "decision-stale"
    assert _names(cfg)[other] == "Mix 2026-10-27"


def test_a_name_its_folder_took_after_the_plan_refuses_the_write_stale(library):
    cfg, ids = library
    made = _node(cfg, "Name 2026-10-27", under=ids.inbox)
    planned = _planned_now(cfg)
    _node(cfg, "Name oct 26", under=ids.inbox)
    with pytest.raises(CratekitError) as caught:
        _write(cfg, planned)
    assert caught.value.cause.reason == "decision-stale"
    assert _names(cfg)[made] == "Name 2026-10-27"


def test_a_write_that_reaches_a_row_it_did_not_plan_is_refused_and_rolled_back(
    library, monkeypatch
):
    cfg, ids = library
    made = _node(cfg, "Name 2026-10-27", under=ids.inbox)
    bystander = _node(cfg, "Bystander", under=ids.elsewhere)
    from pyrekordbox.db6 import Rekordbox6Database

    real = Rekordbox6Database.rename_playlist

    def reaching(self, playlist, name):
        real(self, playlist, name)
        self.get_playlist(ID=bystander).Name = "Touched"

    monkeypatch.setattr(Rekordbox6Database, "rename_playlist", reaching)
    planned = _planned_now(cfg)
    with pytest.raises(CratekitError) as caught:
        _write(cfg, planned)
    assert caught.value.cause.reason == "whitelist-violation"
    names = _names(cfg)
    assert (names[made], names[bystander]) == ("Name 2026-10-27", "Bystander")


def test_a_refusal_part_way_leaves_every_set_before_it_whole_and_a_rerun_finishes(library, remote):
    """Set by set: the first set's job moves with its account playlist, before the second refuses."""
    cfg, ids = library
    first = _set_library(cfg, ids)
    second_old = "5_03_26 Probe Zeta Mix 5-26"
    second_new = "5_03_26 Probe Zeta Mix may 26"
    _node(cfg, second_old, under=ids.inspiration)
    second_job = _succeeded_set_job(cfg, second_old)
    first_id = _recorded(cfg, remote)
    second_id = _recorded(cfg, remote, second_old)
    remote.fail_on, remote.provider_error = {second_id}, True
    _rehearsed("--account")
    code, failed = _redate("--account")
    assert failed["cause"]["reason"] == "unavailable-transient", failed
    assert _frozen(first[2].job_id) == NEW_SET, "the first set is whole before the refusal"
    assert ledger.set_playlist(cfg, NEW_SET).remote_id == first_id
    assert _frozen(second_job.job_id) == second_old

    remote.fail_on = set()
    code, done = _redate("--account")
    assert code == int(ExitCode.OK), done
    assert remote.renamed[-1] == (second_id, second_new)
    assert _frozen(second_job.job_id) == second_new
    assert _frozen(first[2].job_id) == NEW_SET
    assert drive([*VERB, "--account"])[1]["outcome"] == "no_op"


def test_a_job_left_on_its_old_name_after_its_account_moved_is_refrozen_on_a_rerun(library, remote):
    cfg, ids = library
    kept, inbox, job = _set_library(cfg, ids)
    remote_id = _recorded(cfg, remote)
    # Everything but the job moved, as a refreeze lost part way would leave it.
    with _handle(cfg) as handle:
        for one in (kept, inbox):
            handle.get_playlist(ID=one).Name = NEW_SET
        handle.session.commit()
    ledger.rename_set_playlist(cfg, set_common.set_name(OLD_SET), NEW_SET, remote_id)
    code, done = _redate()
    assert code == int(ExitCode.OK), done
    assert _frozen(job.job_id) == NEW_SET


def test_an_inbox_name_and_a_set_name_that_become_one_are_numbered_apart(library):
    cfg, ids = library
    inbox_form = _node(cfg, "5_03_26 Probe Friday Night Mix 2026-05-10", under=ids.inbox)
    set_form = _node(cfg, OLD_SET, under=ids.inbox)
    _rehearsed()
    code, done = _redate()
    assert code == int(ExitCode.OK), done
    names = _names(cfg)
    assert names[set_form] == NEW_SET
    assert names[inbox_form] == f"{NEW_SET} 2"


def test_an_account_that_cannot_be_reached_refuses_before_anything_is_written(
    library, remote, monkeypatch
):
    from cratekit.core.cause import refuse

    cfg, ids = library
    kept, _inbox, job = _set_library(cfg, ids)
    _recorded(cfg, remote)

    def unsigned(_cfg):
        raise refuse("credential-missing", "no streaming provider session is stored")

    monkeypatch.setattr(account_module, "resolve", unsigned)
    _rehearsed("--account")
    code, failed = _redate("--account")
    assert failed["cause"]["reason"] == "credential-missing", failed
    assert _names(cfg)[kept] == OLD_SET
    assert _frozen(job.job_id) == OLD_SET


def test_a_set_its_landing_recorded_by_name_freezes_its_job_on_the_new_name(library):
    """R-1017: a job with no frozen name finds its playlist by the name its landing recorded."""
    cfg, ids = library
    recorded = "6_01_26 Probe Friday Night Mix 5-26"
    kept = _node(cfg, recorded, under=ids.inspiration)
    job = _succeeded_set_job(cfg, None)
    record = session.open_session(cfg, workflow="intake", sources=("library",))
    record.sources["library"] = str(session.SourceState.COMMITTED)
    record.detail[set_playlist.RECORD_KEY] = {"id": kept, "name": recorded, "job": job.job_id}
    record.state = session.SessionState.CLOSED
    session.write_record(record, cfg)
    _rehearsed()
    code, done = _redate()
    assert code == int(ExitCode.OK), done
    assert _names(cfg)[kept] == "6_01_26 Probe Friday Night Mix may 26"
    assert _frozen(job.job_id) == "6_01_26 Probe Friday Night Mix may 26"


def test_a_landings_batch_playlist_is_held(library):
    cfg, ids = library
    batch = _node(cfg, "Promo 2026-10-03", under=ids.inbox)
    record = session.open_session(cfg, workflow="intake", sources=("library",))
    record.detail["batch_playlist"] = {"id": batch, "name": "Promo 2026-10-03"}
    record.state = session.SessionState.CLOSED
    session.write_record(record, cfg)
    code, envelope = drive(VERB)
    assert envelope["outcome"] == "no_op", envelope
    assert _items(envelope, redate.REFERENCED) == {"Promo 2026-10-03": ""}


def test_an_unreadable_session_record_refuses_rather_than_reading_as_none(library):
    cfg, ids = library
    made = _node(cfg, "Name 2026-10-27", under=ids.inbox)
    folder = session.log_dir(cfg)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "unreadable.json").write_text("{not json")
    code, envelope = drive(VERB)
    assert code != int(ExitCode.OK), envelope
    assert "nothing was planned or written" in envelope["cause"]["message"]
    assert _names(cfg)[made] == "Name 2026-10-27"


def test_a_set_name_inside_inspiration_s_subfolder_or_an_inbox_name_in_inspiration_is_elsewhere(
    library,
):
    cfg, ids = library
    sub = _node(cfg, "Older", under=ids.inspiration, folder=True)
    deeper = _node(cfg, OLD_SET, under=sub)
    stray = _node(cfg, "Name 2026-10-27", under=ids.inspiration)
    code, envelope = drive(VERB)
    assert envelope["outcome"] == "no_op", envelope
    assert set(_items(envelope, redate.ELSEWHERE)) == {OLD_SET, "Name 2026-10-27"}
    names = _names(cfg)
    assert (names[deeper], names[stray]) == (OLD_SET, "Name 2026-10-27")


def test_a_new_set_name_another_account_playlist_holds_is_numbered(library, remote):
    cfg, ids = library
    kept, _inbox, job = _set_library(cfg, ids)
    _recorded(cfg, remote)
    _recorded(cfg, remote, NEW_SET)
    _rehearsed("--account")
    code, done = _redate("--account")
    assert code == int(ExitCode.OK), done
    assert _names(cfg)[kept] == f"{NEW_SET} 2"
    assert _frozen(job.job_id) == f"{NEW_SET} 2"
    assert ledger.set_playlist(cfg, f"{NEW_SET} 2") is not None


def test_the_account_gate_answered_before_the_first_is_refused_as_not_reached(library, remote):
    cfg, ids = library
    _set_library(cfg, ids)
    _recorded(cfg, remote)
    _rehearsed("--account")
    code, asked = drive([*VERB, "--account"])
    assert asked["cause"]["detail"]["gate"] == APPROVE, asked
    code, refused = drive(
        ["run", "decide", asked["run_id"], ACCOUNT, "approve", "--actor", "a-person"]
    )
    assert code != int(ExitCode.OK)
    assert refused["cause"]["reason"] == "gate-not-reached", refused


def test_a_rerun_never_guesses_which_numbered_name_a_set_took(library, remote):
    """Round two: a set numbered past another playlist, its account refusing, is held on the rerun."""
    cfg, ids = library
    other = _node(cfg, NEW_SET, under=ids.inspiration)
    kept, _inbox, job = _set_library(cfg, ids)
    remote_id = _recorded(cfg, remote)
    remote.fail_on, remote.provider_error = {remote_id}, True
    _rehearsed("--account")
    code, failed = _redate("--account")
    assert failed["cause"]["reason"] == "unavailable-transient", failed
    assert _names(cfg)[kept] == f"{NEW_SET} 2"

    remote.fail_on = set()
    code, again = drive([*VERB, "--account"])
    assert again["outcome"] == "no_op", again
    assert redate_cli.HELD in _codes(again)
    held = [one for one in again["data"]["items"] if one["action"] == redate.REFERENCED]
    assert [one["id"] for one in held] == [job.job_id]
    assert "numbered" in held[0]["why"]
    assert remote.renamed == [] and _frozen(job.job_id) == OLD_SET
    assert _names(cfg)[other] == NEW_SET


def test_a_job_left_behind_by_a_numbered_rename_is_listed_not_hidden(library):
    cfg, ids = library
    kept, inbox, job = _set_library(cfg, ids)
    _succeeded_set_job(cfg, NEW_SET)
    with _handle(cfg) as handle:
        for one in (kept, inbox):
            handle.get_playlist(ID=one).Name = f"{NEW_SET} 2"
        handle.session.commit()
    code, again = drive(VERB)
    assert again["outcome"] == "no_op", again
    assert redate_cli.HELD in _codes(again)
    assert redate_cli.NOTHING in _codes(again)
    assert [one["id"] for one in again["data"]["items"]] == [job.job_id]
    assert _frozen(job.job_id) == OLD_SET


def test_two_old_set_playlists_of_one_name_in_one_folder_are_held_and_the_rest_renamed(library):
    cfg, ids = library
    first = _node(cfg, OLD_SET, under=ids.inspiration)
    second = _node(cfg, OLD_SET, under=ids.inspiration)
    plain = _node(cfg, "Name 2026-10-27", under=ids.inbox)
    _rehearsed()
    code, done = _redate()
    assert code == int(ExitCode.OK), done
    names = _names(cfg)
    assert (names[first], names[second], names[plain]) == (OLD_SET, OLD_SET, "Name oct 26")
    assert "two playlists in one folder" in " ".join(one["why"] for one in done["data"]["items"])


def test_an_inbox_name_is_numbered_past_a_set_name_renamed_in_inspiration_alone(library):
    cfg, ids = library
    kept = _node(cfg, OLD_SET, under=ids.inspiration)
    inbox_form = _node(cfg, "5_03_26 Probe Friday Night Mix 2026-05-10", under=ids.inbox)
    _rehearsed()
    code, done = _redate()
    assert code == int(ExitCode.OK), done
    names = _names(cfg)
    assert (names[kept], names[inbox_form]) == (NEW_SET, f"{NEW_SET} 2")


@pytest.mark.parametrize("accepted", [True, False], ids=["accepted", "not accepted"])
def test_a_rehearsal_off_the_pin_answers_as_the_version_record_does(library, monkeypatch, accepted):
    """U1099: off the pin, an accepted version rehearses to the plan the live verb writes."""
    cfg, ids = library
    _node(cfg, "Name 2026-10-27", under=ids.inbox)
    live = accept_off_pin(monkeypatch, cfg, accepted=accepted)
    code, rehearsed = drive([*VERB, "--rehearse"])
    if not accepted:
        assert_refused_as_live(code, rehearsed, cfg)
        return
    assert code == int(ExitCode.OK), rehearsed
    assert rehearsed["data"]["totals"]["rehearsal"]["renamed"] == 1
    assert rb_versions.record_path().read_bytes() == live, "the rehearsal wrote the live record"
    code, done = _redate()
    assert code == int(ExitCode.OK), done
    assert set(_names(cfg).values()) >= {"Name oct 26"}


# U1105: the account's set playlists the ledger never recorded


SETS_2026 = "Downloaded Sets 2026"
#: A set with no rekordbox twin, only on the account.
LONE_OLD = "6_17_26 Probe Bass House Mix 6-26"
LONE_NEW = "6_17_26 Probe Bass House Mix jun 26"


def _on_account(fake, title: str, folder: str = SETS_2026) -> str:
    """An account playlist titled ``title`` in the root folder ``folder``, made for the test."""
    folder_id = next(
        (key for key, name in fake.folder_names.items() if name == folder), None
    ) or fake.create_folder(folder)
    remote_id = fake.create_playlist(title)
    fake.move_to_folder(remote_id, folder_id)
    return remote_id


def _account_items(envelope) -> dict[str, dict]:
    return {one["id"] or one["name"]: one for one in envelope["data"]["totals"]["account"]["items"]}


@pytest.mark.parametrize("twin", [NEW_SET, f"{NEW_SET} 2"])
def test_an_unrecorded_account_set_whose_twin_was_renamed_earlier_takes_its_name(
    library, remote, twin
):
    cfg, ids = library
    _node(cfg, twin, under=ids.inspiration)
    _succeeded_set_job(cfg, twin)
    remote_id = _on_account(remote, OLD_SET)
    code, done = _redate("--account", answers=("approve",))
    assert code == int(ExitCode.OK), done
    assert remote.renamed == [(remote_id, twin)]
    recorded = ledger.set_playlist(cfg, twin)
    assert (recorded.remote_id, recorded.year) == (remote_id, "2026")
    assert done["data"]["totals"]["account_renamed"] == 1
    # A RERUN PLANS NOTHING on either side, and asks nothing.
    code, again = drive([*VERB, "--account"])
    assert again["outcome"] == "no_op", again


@pytest.mark.parametrize("other", [False, True])
def test_an_unrecorded_account_set_follows_its_twin_renamed_in_this_run(library, remote, other):
    cfg, ids = library
    if other:
        _node(cfg, NEW_SET, under=ids.inspiration)
    kept, _inbox, job = _set_library(cfg, ids)
    remote_id = _on_account(remote, OLD_SET)
    _rehearsed("--account")
    code, done = _redate("--account")
    assert code == int(ExitCode.OK), done
    to = f"{NEW_SET} 2" if other else NEW_SET
    assert _names(cfg)[kept] == to and _frozen(job.job_id) == to
    assert remote.renamed == [(remote_id, to)]
    assert ledger.set_playlist(cfg, to).remote_id == remote_id
    assert drive([*VERB, "--account"])[1]["outcome"] == "no_op"


def test_an_unrecorded_account_set_with_no_twin_is_renamed_by_the_same_rule(library, remote):
    cfg, _ids = library
    remote_id = _on_account(remote, LONE_OLD)
    code, done = _redate("--account", answers=("approve",))
    assert code == int(ExitCode.OK), done
    assert remote.renamed == [(remote_id, LONE_NEW)]
    assert ledger.set_playlist(cfg, LONE_NEW).remote_id == remote_id
    assert drive([*VERB, "--account"])[1]["outcome"] == "no_op"


def test_a_name_collision_on_the_account_takes_two_as_the_rekordbox_half_does(library, remote):
    cfg, _ids = library
    theirs = _on_account(remote, LONE_NEW)
    remote_id = _on_account(remote, LONE_OLD)
    code, done = _redate("--account", answers=("approve",))
    assert code == int(ExitCode.OK), done
    assert remote.renamed == [(remote_id, f"{LONE_NEW} 2")]
    assert remote.titles[theirs] == LONE_NEW
    assert ledger.set_playlist(cfg, f"{LONE_NEW} 2").remote_id == remote_id


def test_a_set_playlist_outside_the_set_folders_or_in_a_form_cratekit_never_wrote_is_left(
    library, remote
):
    cfg, _ids = library
    away = _on_account(remote, LONE_OLD, folder="2026")
    padded = _on_account(remote, "6_19_26 Probe Lost Episode 093 05-26")
    prefixed = _on_account(remote, f"DOWNLOADED {OLD_SET}")
    mine = _on_account(remote, "Not a set at all")
    code, envelope = drive([*VERB, "--account"])
    assert envelope["outcome"] == "no_op", envelope
    shown = _account_items(envelope)
    assert shown[away]["action"] == redate.ELSEWHERE
    assert "set folders" in shown[away]["why"]
    assert shown[padded]["action"] == redate.ELSEWHERE
    assert "zero padded" in shown[padded]["why"]
    assert shown[prefixed]["action"] == redate.REFERENCED
    assert mine not in shown
    assert redate_cli.ELSEWHERE in _codes(envelope) and redate_cli.HELD in _codes(envelope)
    assert remote.renamed == [] and ledger.set_playlist_names(cfg) == ()


def test_a_second_copy_of_a_recorded_set_is_left_and_the_recorded_one_renamed(library, remote):
    cfg, ids = library
    _set_library(cfg, ids)
    remote_id = _recorded(cfg, remote)
    copy = _on_account(remote, OLD_SET)
    _rehearsed("--account")
    code, done = _redate("--account")
    assert code == int(ExitCode.OK), done
    assert remote.renamed == [(remote_id, NEW_SET)]
    shown = _account_items(done)
    assert shown[copy]["action"] == redate.REFERENCED
    assert "second copy" in shown[copy]["why"]
    assert remote.titles[copy] == OLD_SET


def test_two_unrecorded_account_sets_of_one_name_are_both_left(library, remote):
    cfg, _ids = library
    first = _on_account(remote, LONE_OLD)
    second = _on_account(remote, LONE_OLD, folder="Downloaded Sets 2025")
    code, envelope = drive([*VERB, "--account"])
    assert envelope["outcome"] == "no_op", envelope
    shown = _account_items(envelope)
    assert {shown[first]["action"], shown[second]["action"]} == {redate.REFERENCED}
    assert remote.renamed == []


@pytest.mark.parametrize("change", ["title", "moved", "ledger"])
def test_an_account_playlist_read_stale_is_left_for_the_next_run_and_named(
    library, remote, monkeypatch, change
):
    cfg, _ids = library
    remote_id = _on_account(remote, LONE_OLD)
    real = redate.apply_rest

    def lagging(cfg, account, planned, done):
        # What the plan read is not what the account or the ledger holds now.
        if change == "title":
            account.titles[remote_id] = f"{LONE_OLD} edited"
        elif change == "moved":
            account.placed[remote_id] = account.create_folder("Elsewhere")
        else:
            _recorded(cfg, account, LONE_NEW)
        return real(cfg, account, planned, done)

    monkeypatch.setattr(redate, "apply_rest", lagging)
    code, done = _redate("--account", answers=("approve",))
    assert code == int(ExitCode.OK), done
    assert remote.renamed == []
    assert ledger.set_playlist(cfg, LONE_OLD) is None
    assert (ledger.set_playlist(cfg, LONE_NEW) is None) is (change != "ledger")
    assert redate_cli.STALE in _codes(done)
    assert remote_id in " ".join(one["message"] for one in done["warnings"])
    assert done["data"]["totals"]["account_stale"] == 1


def test_a_set_folder_that_cannot_be_listed_is_named_and_the_rest_planned(library, remote, monkeypatch):
    from cratekit.core.cause import refuse

    cfg, _ids = library
    remote_id = _on_account(remote, LONE_OLD)
    _on_account(remote, OLD_SET, folder="Downloaded Sets 2025")
    unread = next(key for key, name in remote.folder_names.items() if name == "Downloaded Sets 2025")
    listed = remote.folder_playlists

    def refusing(folder_id):
        if folder_id == unread:
            raise refuse("unavailable-transient", "the provider did not answer")
        return listed(folder_id)

    monkeypatch.setattr(remote, "folder_playlists", refusing)
    code, done = _redate("--account", answers=("approve",))
    assert code == int(ExitCode.OK), done
    assert remote.renamed == [(remote_id, LONE_NEW)]
    shown = _account_items(done)
    assert shown["Downloaded Sets 2025"]["action"] == redate.REFERENCED
    assert "could not be listed" in shown["Downloaded Sets 2025"]["why"]
    assert redate_cli.UNREAD in _codes(done) and redate_cli.HELD not in _codes(done)


def test_the_account_digest_moves_with_the_account_items_and_the_rekordbox_one_does_not(
    library, remote
):
    from cratekit.core import tree_registry

    cfg, ids = library
    _set_library(cfg, ids)

    def planned():
        with _handle(cfg, require_closed=False, check_app_version=False) as handle:
            return redate.plan(
                cfg, handle, declared=DECLARED, registry=tree_registry.read(cfg),
                account=True, remote=remote,
            )

    before = planned()
    remote_id = _on_account(remote, LONE_OLD)
    after = planned()
    assert after.digest == before.digest
    assert after.account_digest != before.account_digest
    # Another old form, another item: the digest moves again.
    remote.titles[remote_id] = "6_17_26 Probe Bass House Mix 7-26"
    assert planned().account_digest not in {before.account_digest, after.account_digest}


def test_the_ledger_records_a_found_set_playlist_once_and_never_over_another(machine):
    cfg = machine
    assert ledger.record_found_set_playlist(cfg, LONE_NEW, "pl-9", "2026") is True
    assert ledger.record_found_set_playlist(cfg, LONE_NEW, "pl-9", "2026") is False
    with pytest.raises(CratekitError):
        ledger.record_found_set_playlist(cfg, LONE_NEW, "pl-10", "2026")
    assert ledger.set_playlist(cfg, LONE_NEW).remote_id == "pl-9"
    assert ledger.product_made(cfg, "pl-9")


def test_a_set_folder_the_ledger_records_under_another_title_is_read_with_its_year(library, remote):
    cfg, _ids = library
    remote_id = _on_account(remote, LONE_OLD, folder="Sets kept")
    folder_id = next(key for key, name in remote.folder_names.items() if name == "Sets kept")
    ledger.reserve_set_folder(cfg, "Downloaded Sets 2025", lambda: folder_id)
    code, done = _redate("--account", answers=("approve",))
    assert code == int(ExitCode.OK), done
    assert remote.renamed == [(remote_id, LONE_NEW)]
    assert ledger.set_playlist(cfg, LONE_NEW).year == "2025"


def test_the_ledgers_own_set_playlist_in_a_set_folder_is_renamed_once_by_its_record(
    library, remote
):
    cfg, ids = library
    _set_library(cfg, ids)
    remote_id = _recorded(cfg, remote)
    folder_id = remote.create_folder(SETS_2026)
    remote.move_to_folder(remote_id, folder_id)
    _rehearsed("--account")
    code, done = _redate("--account")
    assert code == int(ExitCode.OK), done
    assert remote.renamed == [(remote_id, NEW_SET)]
    account = done["data"]["totals"]["account"]["items"]
    assert [one["recorded"] for one in account if one["kind"] == "account"] == [True]


@pytest.mark.parametrize("reader", ["made", "mark"])
def test_an_unrecorded_account_set_another_reader_holds_is_left(library, remote, monkeypatch, reader):
    cfg, _ids = library
    remote_id = _on_account(remote, LONE_OLD)
    if reader == "made":
        monkeypatch.setattr(ledger, "product_made", lambda _cfg, one: one == remote_id)
    else:
        mark_record.MarkRecord(cfg).record_marked(
            "set-pass", {remote_id: (LONE_OLD, f"DOWNLOADED {LONE_OLD}")}
        )
    code, envelope = drive([*VERB, "--account"])
    assert envelope["outcome"] == "no_op", envelope
    shown = _account_items(envelope)[remote_id]
    assert shown["action"] == redate.REFERENCED
    assert ("another kind" if reader == "made" else "archive pass's mark") in shown["why"]
    assert remote.renamed == []


def test_an_unrecorded_account_set_whose_twin_is_held_is_left_with_it(library, remote):
    cfg, ids = library
    _node(cfg, OLD_SET, under=ids.inspiration)
    job = _succeeded_set_job(cfg, OLD_SET)
    with jobs.open_store() as store, store.immediate() as conn:
        conn.execute("UPDATE jobs SET state = ? WHERE job_id = ?", ("running", job.job_id))
    remote_id = _on_account(remote, OLD_SET)
    code, envelope = drive([*VERB, "--account"])
    assert envelope["outcome"] == "no_op", envelope
    shown = _account_items(envelope)[remote_id]
    assert shown["action"] == redate.REFERENCED and "has not finished" in shown["why"]
    assert remote.renamed == []


def test_an_unrecorded_account_set_whose_twin_cannot_be_told_is_left(library, remote):
    cfg, ids = library
    _node(cfg, NEW_SET, under=ids.inspiration)
    _node(cfg, f"{NEW_SET} 2", under=ids.inspiration)
    remote_id = _on_account(remote, OLD_SET)
    code, envelope = drive([*VERB, "--account"])
    assert envelope["outcome"] == "no_op", envelope
    shown = _account_items(envelope)[remote_id]
    assert shown["action"] == redate.REFERENCED and "several numbers" in shown["why"]
    assert remote.renamed == []


def test_an_unrecorded_copy_of_a_set_the_ledger_holds_under_its_new_name_is_left(library, remote):
    cfg, ids = library
    _node(cfg, NEW_SET, under=ids.inspiration)
    _recorded(cfg, remote, NEW_SET)
    copy = _on_account(remote, OLD_SET)
    code, envelope = drive([*VERB, "--account"])
    assert envelope["outcome"] == "no_op", envelope
    shown = _account_items(envelope)[copy]
    assert shown["action"] == redate.REFERENCED and "second copy" in shown["why"]
    assert remote.renamed == []


@pytest.mark.parametrize("folder", [SETS_2026, "Downloaded Sets 2025"])
def test_a_twins_name_another_playlist_in_the_set_folders_holds_is_left(library, remote, folder):
    cfg, ids = library
    _node(cfg, NEW_SET, under=ids.inspiration)
    theirs = _on_account(remote, NEW_SET, folder=folder)
    remote_id = _on_account(remote, OLD_SET)
    code, envelope = drive([*VERB, "--account"])
    assert envelope["outcome"] == "no_op", envelope
    shown = _account_items(envelope)[remote_id]
    assert shown["action"] == redate.REFERENCED and "already taken" in shown["why"]
    assert remote.renamed == [] and remote.titles[theirs] == NEW_SET


@pytest.mark.parametrize("where", ["elsewhere", "subfolder"])
def test_an_unrecorded_account_set_whose_twin_is_left_elsewhere_is_left_with_it(
    library, remote, where
):
    """Round one: a twin outside INBOX and INSPIRATION was read as no twin, and the pair split."""
    cfg, ids = library
    under = ids.elsewhere if where == "elsewhere" else _node(
        cfg, "Older", under=ids.inspiration, folder=True
    )
    twin = _node(cfg, OLD_SET, under=under)
    remote_id = _on_account(remote, OLD_SET)
    code, envelope = drive([*VERB, "--account"])
    assert envelope["outcome"] == "no_op", envelope
    shown = _account_items(envelope)[remote_id]
    assert shown["action"] == redate.REFERENCED and "outside the folders" in shown["why"]
    assert remote.renamed == [] and _names(cfg)[twin] == OLD_SET


def test_a_job_only_an_unrecorded_account_set_carries_moves_with_it_and_a_rerun_asks_nothing(
    library, remote
):
    """Round one: the job was left on the old name, so the rerun asked the rekordbox gate."""
    cfg, _ids = library
    job = _succeeded_set_job(cfg, OLD_SET)
    remote_id = _on_account(remote, OLD_SET)
    code, done = _redate("--account", answers=("approve",))
    assert code == int(ExitCode.OK), done
    assert remote.renamed == [(remote_id, NEW_SET)]
    assert _frozen(job.job_id) == NEW_SET
    assert done["data"]["totals"]["refrozen"] == 1
    assert drive([*VERB, "--account"])[1]["outcome"] == "no_op"


def test_a_retitle_refused_after_the_record_is_finished_by_the_rerun(library, remote):
    """Round one: a retitle answered as failed left no record, and the rerun said nothing was left."""
    cfg, _ids = library
    remote_id = _on_account(remote, LONE_OLD)
    remote.fail_on, remote.provider_error = {remote_id}, True
    code, failed = _redate("--account", answers=("approve",))
    assert failed["cause"]["reason"] == "unavailable-transient", failed
    assert ledger.set_playlist(cfg, LONE_OLD).remote_id == remote_id

    remote.fail_on = set()
    code, done = _redate("--account", answers=("approve",))
    assert code == int(ExitCode.OK), done
    assert remote.renamed[-1] == (remote_id, LONE_NEW)
    assert ledger.set_playlist(cfg, LONE_NEW).remote_id == remote_id
    assert ledger.set_playlist(cfg, LONE_OLD) is None
    assert drive([*VERB, "--account"])[1]["outcome"] == "no_op"


@pytest.mark.parametrize("fails", ["retitle", "record"])
def test_a_found_set_whose_retitle_fails_after_its_twin_moved_is_finished_unnumbered(
    library, remote, monkeypatch, fails
):
    """Round two: the job moved before the retitle, so the rerun numbered the account copy ` 2`."""
    cfg, ids = library
    kept, _inbox, job = _set_library(cfg, ids)
    remote_id = _on_account(remote, OLD_SET)
    if fails == "retitle":
        remote.fail_on, remote.provider_error = {remote_id}, True
    else:
        real, calls = ledger.rename_set_playlist, []

        def once(*args):
            calls.append(args)
            if len(calls) == 1:
                raise OSError("the ledger could not be written")
            return real(*args)

        monkeypatch.setattr(ledger, "rename_set_playlist", once)
    _rehearsed("--account")
    code, failed = _redate("--account")
    assert code != int(ExitCode.OK), failed
    assert _names(cfg)[kept] == NEW_SET
    assert _frozen(job.job_id) == OLD_SET

    remote.fail_on = set()
    code, done = _redate("--account")
    assert code == int(ExitCode.OK), done
    assert remote.titles[remote_id] == NEW_SET and _frozen(job.job_id) == NEW_SET
    assert ledger.set_playlist(cfg, NEW_SET).remote_id == remote_id
    assert ledger.set_playlist_names(cfg) == (NEW_SET,)
    assert drive([*VERB, "--account"])[1]["outcome"] == "no_op"


def test_a_found_set_left_stale_moves_no_job_only_it_carries(library, remote, monkeypatch):
    cfg, _ids = library
    job = _succeeded_set_job(cfg, OLD_SET)
    remote_id = _on_account(remote, OLD_SET)
    real = redate.apply_rest

    def lagging(cfg, account, planned, done):
        account.titles[remote_id] = f"{OLD_SET} edited"
        return real(cfg, account, planned, done)

    monkeypatch.setattr(redate, "apply_rest", lagging)
    code, done = _redate("--account", answers=("approve",))
    assert code == int(ExitCode.OK), done
    assert redate_cli.STALE in _codes(done)
    assert _frozen(job.job_id) == OLD_SET and done["data"]["totals"]["refrozen"] == 0


@pytest.mark.parametrize("job_state", ["running", "numbered"])
def test_a_found_set_whose_only_job_cannot_follow_it_is_left(library, remote, job_state):
    cfg, ids = library
    job = _succeeded_set_job(cfg, OLD_SET)
    if job_state == "running":
        with jobs.open_store() as store, store.immediate() as conn:
            conn.execute("UPDATE jobs SET state = ? WHERE job_id = ?", ("running", job.job_id))
    else:
        _node(cfg, f"{NEW_SET} 2", under=ids.inspiration)
    remote_id = _on_account(remote, OLD_SET)
    code, envelope = drive([*VERB, "--account"])
    assert envelope["outcome"] == "no_op", envelope
    shown = _account_items(envelope)[remote_id]
    assert shown["action"] == redate.REFERENCED
    assert ("has not finished" if job_state == "running" else "still frozen") in shown["why"]
    assert remote.renamed == [] and _frozen(job.job_id) == OLD_SET


def test_the_account_digest_carries_the_jobs_only_an_account_set_moves(library, remote):
    from cratekit.core import tree_registry

    cfg, _ids = library
    _on_account(remote, OLD_SET)

    def planned():
        with _handle(cfg, require_closed=False, check_app_version=False) as handle:
            return redate.plan(
                cfg, handle, declared=DECLARED, registry=tree_registry.read(cfg),
                account=True, remote=remote,
            )

    before = planned()
    job = _succeeded_set_job(cfg, OLD_SET)
    after = planned()
    assert [one.job_id for one in after.account_refreezes] == [job.job_id]
    assert after.digest == before.digest and after.account_digest != before.account_digest


# U1110: the set playlists an export filed in the account's Exports folder


EXPORTS = "Exports"
#: The export ledger's key for the set's INSPIRATION playlist, its library path.
EXPORT_KEY = f"INSPIRATION/{OLD_SET}"


def _exported(cfg, fake, title: str = OLD_SET, key: str | None = EXPORT_KEY) -> str:
    """A playlist in the account's Exports folder, recorded by ``export playlist`` under ``key``."""
    remote_id = _on_account(fake, title, folder=EXPORTS)
    if key is not None:
        ledger.record_playlist(cfg, key, remote_id)
    return remote_id


@pytest.mark.parametrize("twin", [True, False])
def test_an_exported_set_copy_its_export_ledger_records_is_renamed_and_its_record_moved(
    library, remote, twin
):
    cfg, ids = library
    if twin:
        _node(cfg, NEW_SET, under=ids.inspiration)
        _succeeded_set_job(cfg, NEW_SET)
    remote_id = _exported(cfg, remote)
    if not twin:
        # ITS RECORD NAMES A PLAYLIST REKORDBOX NO LONGER CARRIES (round two).
        code, envelope = drive([*VERB, "--account"])
        assert envelope["outcome"] == "no_op", envelope
        assert _account_items(envelope)[remote_id]["action"] == redate.REFERENCED
        assert remote.renamed == []
        return
    code, done = _redate("--account", answers=("approve",))
    assert code == int(ExitCode.OK), done
    assert remote.renamed == [(remote_id, NEW_SET)]
    assert ledger.playlist_remote_id(cfg, f"INSPIRATION/{NEW_SET}") == remote_id
    assert ledger.playlist_remote_id(cfg, EXPORT_KEY) is None
    # AN EXPORT'S COPY IS NEVER RECORDED AS THE SET.
    assert ledger.set_playlist_names(cfg) == ()
    assert remote.placed[remote_id] == next(
        key for key, name in remote.folder_names.items() if name == EXPORTS
    )
    assert drive([*VERB, "--account"])[1]["outcome"] == "no_op"


def test_an_exported_copy_whose_record_is_already_under_its_new_name_says_so_at_the_gate(
    library, remote
):
    """R-2637: the record stays where it is, so the gate never names a move onto itself."""
    cfg, ids = library
    _node(cfg, NEW_SET, under=ids.inspiration)
    _succeeded_set_job(cfg, NEW_SET)
    moved = f"INSPIRATION/{NEW_SET}"
    remote_id = _exported(cfg, remote, key=moved)
    code, asked = drive([*VERB, "--account"])
    assert code == int(ExitCode.DECISION_REQUIRED), asked
    (line,) = asked["cause"]["detail"]["shown"]["account playlists"]
    assert line == (
        f"{remote_id}: {OLD_SET} -> {NEW_SET} "
        f"(an export's copy in {EXPORTS}, its record already {moved})"
    )
    assert f"{moved} -> {moved}" not in line


@pytest.mark.parametrize("when", ["earlier", "this run"])
def test_an_unrecorded_exported_set_copy_follows_its_twin_and_records_nothing(
    library, remote, when
):
    cfg, ids = library
    job = None
    if when == "earlier":
        _node(cfg, NEW_SET, under=ids.inspiration)
        _succeeded_set_job(cfg, NEW_SET)
    else:
        kept, _inbox, job = _set_library(cfg, ids)
        _rehearsed("--account")
    remote_id = _exported(cfg, remote, key=None)
    code, done = _redate("--account", answers=("approve", "approve"))
    assert code == int(ExitCode.OK), done
    assert remote.renamed == [(remote_id, NEW_SET)]
    assert ledger.set_playlist_names(cfg) == ()
    assert ledger.exported_keys(cfg) == {}
    if job is not None:
        assert _names(cfg)[kept] == NEW_SET and _frozen(job.job_id) == NEW_SET
    shown = _account_items(done)
    assert shown[remote_id]["exported"] is True
    assert drive([*VERB, "--account"])[1]["outcome"] == "no_op"


def test_an_exported_copy_nothing_shows_cratekit_made_is_listed_elsewhere_and_left(
    library, remote
):
    cfg, _ids = library
    lone = _exported(cfg, remote, LONE_OLD, key=None)
    current = _exported(cfg, remote, LONE_NEW, key=None)
    padded = _exported(cfg, remote, "6_19_26 Probe Lost Episode 093 05-26", key=None)
    code, envelope = drive([*VERB, "--account"])
    assert envelope["outcome"] == "no_op", envelope
    shown = _account_items(envelope)
    assert shown[lone]["action"] == redate.ELSEWHERE
    assert "Exports" in shown[lone]["why"] and "export ledger" in shown[lone]["why"]
    assert shown[lone]["exported"] is True
    # A NAME ALREADY IN THE NEW FORM is not listed at all.
    assert current not in shown
    assert "zero padded" in shown[padded]["why"]
    assert redate_cli.ELSEWHERE in _codes(envelope)
    assert remote.renamed == []


def test_a_set_with_a_copy_in_a_set_folder_and_one_in_exports_renames_both_to_its_name(
    library, remote
):
    cfg, ids = library
    _node(cfg, NEW_SET, under=ids.inspiration)
    _succeeded_set_job(cfg, NEW_SET)
    kept = _on_account(remote, OLD_SET)
    copy = _exported(cfg, remote)
    code, done = _redate("--account", answers=("approve",))
    assert code == int(ExitCode.OK), done
    assert sorted(remote.renamed) == sorted([(kept, NEW_SET), (copy, NEW_SET)])
    # Only the set folder's is the set's own; the export keeps its own record.
    assert ledger.set_playlist(cfg, NEW_SET).remote_id == kept
    assert ledger.playlist_remote_id(cfg, f"INSPIRATION/{NEW_SET}") == copy
    assert drive([*VERB, "--account"])[1]["outcome"] == "no_op"


def test_a_set_the_ledger_records_but_filed_in_exports_is_renamed_once_by_its_record(
    library, remote
):
    cfg, ids = library
    _set_library(cfg, ids)
    remote_id = _recorded(cfg, remote)
    remote.move_to_folder(remote_id, remote.create_folder(EXPORTS))
    _rehearsed("--account")
    code, done = _redate("--account")
    assert code == int(ExitCode.OK), done
    assert remote.renamed == [(remote_id, NEW_SET)]
    assert ledger.set_playlist(cfg, NEW_SET).remote_id == remote_id
    shown = [one for one in _account_items(done).values() if one["kind"] == "account"]
    assert [(one["id"], one["exported"]) for one in shown] == [(remote_id, False)]


def test_two_exported_copies_of_one_name_are_both_left(library, remote):
    cfg, ids = library
    _node(cfg, NEW_SET, under=ids.inspiration)
    first = _exported(cfg, remote, key=None)
    second = _exported(cfg, remote, key=None)
    code, envelope = drive([*VERB, "--account"])
    assert envelope["outcome"] == "no_op", envelope
    shown = _account_items(envelope)
    assert {shown[first]["action"], shown[second]["action"]} == {redate.REFERENCED}
    assert "Exports" in shown[first]["why"]
    assert remote.renamed == []


@pytest.mark.parametrize("held", ["path", "twice", "taken", "kind", "shelf", "twin", "mark"])
def test_an_exported_copy_whose_record_or_name_cannot_follow_it_is_held(
    library, remote, held
):
    cfg, ids = library
    if held == "twin":
        # Its set in rekordbox is held: two of its playlists in one folder.
        _node(cfg, OLD_SET, under=ids.inspiration)
        _node(cfg, OLD_SET, under=ids.inspiration)
    else:
        _node(cfg, NEW_SET, under=ids.inspiration)
    key = {"path": "INSPIRATION/Another name 5-26", "kind": None}.get(held, EXPORT_KEY)
    remote_id = _exported(cfg, remote, key=key)
    if held == "twice":
        ledger.record_playlist(cfg, f"Crates/{OLD_SET}", remote_id)
    elif held == "taken":
        ledger.record_playlist(cfg, f"INSPIRATION/{NEW_SET}", "pl-other")
    elif held == "kind":
        ledger.reserve_label_dated(cfg, "label-1", "2026", lambda: remote_id)
    elif held == "shelf":
        _exported(cfg, remote, NEW_SET, key=None)
    elif held == "mark":
        mark_record.MarkRecord(cfg).record_marked(
            "set-pass", {remote_id: (OLD_SET, f"DOWNLOADED {OLD_SET}")}
        )
    code, envelope = drive([*VERB, "--account"])
    assert envelope["outcome"] == "no_op", envelope
    shown = _account_items(envelope)
    assert shown[remote_id]["action"] == redate.REFERENCED, shown[remote_id]
    assert remote.renamed == []


@pytest.mark.parametrize("change", ["title", "moved", "record", "taken"])
def test_an_exported_copy_read_stale_is_left_for_the_next_run_and_named(
    library, remote, monkeypatch, change
):
    cfg, ids = library
    _node(cfg, NEW_SET, under=ids.inspiration)
    remote_id = _exported(cfg, remote)
    real = redate.apply_rest

    def lagging(cfg, account, planned, done):
        if change == "title":
            account.titles[remote_id] = f"{OLD_SET} edited"
        elif change == "moved":
            account.placed[remote_id] = account.create_folder("Elsewhere")
        elif change == "record":
            ledger.record_playlist(cfg, f"Crates/{OLD_SET}", remote_id)
        else:
            ledger.record_playlist(cfg, f"INSPIRATION/{NEW_SET}", "pl-other")
        return real(cfg, account, planned, done)

    monkeypatch.setattr(redate, "apply_rest", lagging)
    code, done = _redate("--account", answers=("approve",))
    assert code == int(ExitCode.OK), done
    assert remote.renamed == []
    assert ledger.playlist_remote_id(cfg, EXPORT_KEY) == remote_id
    assert redate_cli.STALE in _codes(done)
    assert done["data"]["totals"]["account_stale"] == 1


def test_the_ledger_moves_an_exported_playlists_record_only_with_its_identifier(machine):
    cfg = machine
    ledger.record_playlist(cfg, "A/old", "pl-1")
    ledger.record_playlist(cfg, "A/held", "pl-2")
    with pytest.raises(CratekitError):
        ledger.rename_exported_playlist(cfg, "A/old", "A/held", "pl-1")
    with pytest.raises(CratekitError):
        ledger.rename_exported_playlist(cfg, "A/old", "A/new", "pl-9")
    assert ledger.rename_exported_playlist(cfg, "A/old", "A/new", "pl-1") is True
    assert ledger.rename_exported_playlist(cfg, "A/old", "A/new", "pl-1") is False
    assert ledger.playlist_remote_id(cfg, "A/new") == "pl-1"
    assert ledger.playlist_remote_id(cfg, "A/old") is None
    assert ledger.exported_keys(cfg) == {"pl-1": ("A/new",), "pl-2": ("A/held",)}


def test_an_exported_copy_whose_name_a_playlist_outside_the_landing_folders_keeps_is_held(
    library, remote
):
    """Round one: exported from a Crates playlist rekordbox leaves, it was renamed and rekeyed."""
    cfg, ids = library
    kept, _inbox, _job = _set_library(cfg, ids)
    _node(cfg, OLD_SET, under=ids.elsewhere)
    remote_id = _exported(cfg, remote, key=None)
    _rehearsed("--account")
    code, done = _redate("--account", answers=("approve",))
    assert code == int(ExitCode.OK), done
    assert _names(cfg)[kept] == NEW_SET
    shown = _account_items(done)
    assert shown[remote_id]["action"] == redate.REFERENCED
    assert "outside the folders" in shown[remote_id]["why"]
    assert remote.renamed == [] and remote.titles[remote_id] == OLD_SET


def test_an_exported_copy_whose_record_is_already_under_its_new_name_is_retitled_alone(
    library, remote
):
    """Round one: an export since the rekordbox rename left its copy held for ever."""
    cfg, ids = library
    _node(cfg, NEW_SET, under=ids.inspiration)
    remote_id = _exported(cfg, remote, key=f"INSPIRATION/{NEW_SET}")
    code, done = _redate("--account", answers=("approve",))
    assert code == int(ExitCode.OK), done
    assert remote.renamed == [(remote_id, NEW_SET)]
    assert ledger.exported_keys(cfg) == {remote_id: (f"INSPIRATION/{NEW_SET}",)}
    assert drive([*VERB, "--account"])[1]["outcome"] == "no_op"


def test_an_exported_copy_whose_retitle_is_refused_after_its_record_moved_is_finished(
    library, remote
):
    """Round one: the record moved after the title, so a refused move was never finished."""
    cfg, ids = library
    _node(cfg, NEW_SET, under=ids.inspiration)
    remote_id = _exported(cfg, remote)
    remote.fail_on, remote.provider_error = {remote_id}, True
    code, failed = _redate("--account", answers=("approve",))
    assert failed["cause"]["reason"] == "unavailable-transient", failed
    assert ledger.playlist_remote_id(cfg, f"INSPIRATION/{NEW_SET}") == remote_id
    remote.fail_on = set()
    code, done = _redate("--account", answers=("approve",))
    assert code == int(ExitCode.OK), done
    assert remote.renamed[-1] == (remote_id, NEW_SET)
    assert ledger.exported_keys(cfg) == {remote_id: (f"INSPIRATION/{NEW_SET}",)}
    assert drive([*VERB, "--account"])[1]["outcome"] == "no_op"


def test_an_exported_copy_of_a_set_the_ledger_holds_under_its_new_name_is_renamed(
    library, remote
):
    cfg, ids = library
    _node(cfg, NEW_SET, under=ids.inspiration)
    kept = _recorded(cfg, remote, NEW_SET)
    copy = _exported(cfg, remote)
    code, done = _redate("--account", answers=("approve",))
    assert code == int(ExitCode.OK), done
    assert remote.renamed == [(copy, NEW_SET)]
    assert ledger.set_playlist(cfg, NEW_SET).remote_id == kept


def test_an_exports_titled_folder_the_ledger_records_for_sets_is_read_as_a_set_folder(
    library, remote
):
    cfg, _ids = library
    remote_id = _on_account(remote, LONE_OLD, folder=EXPORTS)
    folder_id = remote.placed[remote_id]
    ledger.reserve_set_folder(cfg, "Downloaded Sets 2025", lambda: folder_id)
    code, done = _redate("--account", answers=("approve",))
    assert code == int(ExitCode.OK), done
    assert remote.renamed == [(remote_id, LONE_NEW)]
    assert ledger.set_playlist(cfg, LONE_NEW).year == "2025"


@pytest.mark.parametrize("source", ["deleted", "kept by hand"])
def test_an_exported_copy_whose_record_names_no_playlist_of_its_set_is_held(
    library, remote, source
):
    """Round two: one exported from a Crates playlist since deleted was renamed as the set's."""
    cfg, ids = library
    kept, _inbox, _job = _set_library(cfg, ids)
    if source == "kept by hand":
        _node(cfg, "A crate of my own", under=ids.elsewhere)
    remote_id = _exported(cfg, remote, key=f"Crates/{OLD_SET}")
    _rehearsed("--account")
    code, done = _redate("--account", answers=("approve",))
    assert code == int(ExitCode.OK), done
    assert _names(cfg)[kept] == NEW_SET
    shown = _account_items(done)
    assert shown[remote_id]["action"] == redate.REFERENCED
    assert "not one of its set's playlists" in shown[remote_id]["why"]
    assert remote.renamed == []
    assert ledger.playlist_remote_id(cfg, f"Crates/{OLD_SET}") == remote_id


def test_an_exported_copy_its_record_names_is_renamed_though_a_crate_keeps_the_old_name(
    library, remote
):
    """Round two: the record says which playlist it came from, so a namesake elsewhere does not hold it."""
    cfg, ids = library
    kept, _inbox, _job = _set_library(cfg, ids)
    _node(cfg, OLD_SET, under=ids.elsewhere)
    remote_id = _exported(cfg, remote)
    _rehearsed("--account")
    code, done = _redate("--account")
    assert code == int(ExitCode.OK), done
    assert remote.renamed == [(remote_id, NEW_SET)]
    assert ledger.playlist_remote_id(cfg, f"INSPIRATION/{NEW_SET}") == remote_id


def test_a_change_pending_before_the_write_is_refused_by_its_own_check_after_a_flushing_recheck(
    library, monkeypatch
):
    """U1174: SQLAlchemy 2.1 flushes in the recheck's reads and 2.0 does not, forced here.

    A reading before taken after the recheck held the pending rename, so the
    renames' own check saw no change; it is taken first, without the flush.
    """
    from cratekit.core import tree_registry

    cfg, ids = library
    _node(cfg, "Mix 2026-10-27", under=ids.inbox)
    registry = tree_registry.read(cfg)
    approved = redate_cli.planned(cfg, declared=DECLARED, registry=registry, account=False)
    assert approved.renames, "the plan renames something, so the write reaches its check"
    before = _names(cfg)
    real_recheck, real_write = redate._recheck, redate.write

    def flushing(db, *args):
        db.session.flush()
        return real_recheck(db, *args)

    def pending(cfg, db, *args, **kwargs):
        db.get_playlist(ID=ids.elsewhere).Name = "Renamed Pending"
        return real_write(cfg, db, *args, **kwargs)

    monkeypatch.setattr(redate, "_recheck", flushing)
    monkeypatch.setattr(redate, "write", pending)
    with pytest.raises(CratekitError) as caught:
        redate_cli.written(cfg, approved, registry)
    assert caught.value.cause.reason == "whitelist-violation", caught.value.cause
    assert "the renames reached rows the plan did not name" in caught.value.cause.message
    assert _names(cfg) == before
