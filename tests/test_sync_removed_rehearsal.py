"""``crate sync removed`` on the rehearsal rule, always rehearsed (U1178).

Every removal changes what the collection holds, so every plan that writes is
rehearsed: the gate shows the rule's three facts, an apply with no equal
rehearsal is refused ``rehearsal-required`` for every actor, and ``crate --run
RUN sync removed --rehearse`` takes the rows the run's gate showed out of a
copy, asking the account nothing and writing nothing live.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pytest

from cratekit.core import config
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rehearsal, rehearsal_rule, rehearsal_scoped, rehearsal_verbs
from cratekit.label import catalogue
from cratekit.modules.outbound import account as outbound_account
from cratekit.sync import removed, removed_cli
from tests._sync_builders import exited, failed
from tests.cli_drive import drive
from tests.test_sync_removed import (
    VERB,
    _decided,
    _every_table,
    _folder_of,
    _row,
    sunset,
)
from tests.test_sync_removed import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_sync_removed import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_sync_removed import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_sync_removed import five_landed as five_landed  # noqa: PLC0414
from tests.test_sync_removed import fresh_cache as fresh_cache  # noqa: PLC0414
from tests.test_sync_removed import library as library  # noqa: PLC0414
from tests.test_sync_removed import machine as machine  # noqa: PLC0414
from tests.test_sync_removed import native_library as native_library  # noqa: PLC0414
from tests.test_sync_removed import offline as offline  # noqa: PLC0414
from tests.test_sync_removed import one_offered as one_offered  # noqa: PLC0414
from tests.test_sync_removed import pinned_day as pinned_day  # noqa: PLC0414
from tests.test_sync_removed import silence as silence  # noqa: PLC0414

REHEARSE = "--rehearse"


def _shown() -> dict:
    """The plan's gate, shown and left waiting: the refusal that asked it."""
    code, refused = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    return refused


def _rehearsed(run_id: str) -> dict:
    return exited(drive(["--run", run_id, *VERB, REHEARSE]))


def _decide(run_id: str, actor: str, digest: str) -> None:
    exited(
        drive(
            [
                "run", "decide", run_id, removed_cli.CONFIRM_GATE, "apply", "--actor", actor,
                "--expect-digest", digest,
            ]
        )
    )


def _digest(refused: dict) -> str:
    return refused["cause"]["detail"]["shown"]["digest"]


def _hashed(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _live(cfg: config.Config) -> tuple:
    """The live database's bytes and the live library state folder, file by file."""
    return _hashed(Path(cfg.library.db_path)), rehearsal_scoped.state_listing(cfg)


def _called(*_args, **_kwargs):
    raise AssertionError("the rehearsal asked a provider")


def _no_provider(monkeypatch) -> None:
    """A provider double that fails on any call: the account and the catalogue alike."""
    monkeypatch.setattr(catalogue, "resolve", _called)
    monkeypatch.setattr(outbound_account, "resolve", _called)


@pytest.fixture
def no_calls(monkeypatch):
    _no_provider(monkeypatch)


@pytest.mark.parametrize("actor", ["session", "app", "a-phone-id"])
def test_an_unrehearsed_apply_is_refused_for_every_actor_and_writes_nothing(one_offered, actor):
    cfg = one_offered
    refused = _shown()
    before = _every_table(cfg)
    _decide(refused["run_id"], actor, _digest(refused))

    out = failed(drive(["--run", refused["run_id"], *VERB]))

    assert out["cause"]["reason"] == rehearsal_verbs.REHEARSAL_REQUIRED, out
    assert out["cause"]["detail"]["actor"] == actor
    assert out["cause"]["detail"]["verb"] == removed_cli.VERB.name
    assert f"crate --run {refused['run_id']} sync removed --rehearse" in out["cause"]["message"]
    assert _every_table(cfg) == before


def test_the_gate_shows_what_the_plan_writes_the_requirement_and_the_verdict(one_offered):
    shown = _shown()["cause"]["detail"]["shown"]

    assert shown["plan writes"] == {"adds": 0, "changes": 1}
    assert "1 change(s) to what the library already holds" in shown["rehearsal requirement"]
    assert shown["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_NONE


@pytest.mark.rehearsal_unproven
def test_a_rehearsal_under_the_run_asks_no_provider_and_writes_nothing_live_then_the_apply_lands(
    one_offered, monkeypatch
):
    cfg = one_offered
    offered = _row(cfg, "New1")
    music = Path(_folder_of(cfg, offered))
    refused = _shown()
    refused_run = refused["run_id"]
    tables, live = _every_table(cfg), _live(cfg)
    listing = sorted(one.name for one in music.parent.iterdir())

    # The provider doubles that fail on any call, installed once the gate showed.
    _no_provider(monkeypatch)
    out = _rehearsed(refused_run)

    facts = out["data"]["totals"]["rehearsal"]
    assert facts["verdict"] == "rehearsed" and facts["removed"] == 1 and facts["area removed"]
    assert facts["plan_digest"] == _digest(refused)
    assert facts["folders witnessed"] == 1 and facts["folders not found"] == []
    assert [one["code"] for one in out["warnings"]] == [removed_cli.REHEARSED]
    # NOTHING LIVE: the database, the state folder, the music folder.
    assert _every_table(cfg) == tables and _live(cfg) == live
    assert sorted(one.name for one in music.parent.iterdir()) == listing

    # The account answers again for the apply's own replan.
    sunset(monkeypatch, "New2", "Held2", "Held3")
    code, again = drive(["--run", refused_run, *VERB])
    assert code == int(ExitCode.DECISION_REQUIRED), again
    assert again["cause"]["detail"]["shown"]["rehearsal_verdict"]["verdict"] == "equal"
    acted = _decided(code, again, "apply")
    exited(acted)
    assert not _row_present(cfg, offered)
    proven = rehearsal_rule.last_proven(removed_cli.VERB.name)
    assert proven is not None and proven["run_id"] == refused_run


def _row_present(cfg: config.Config, content_id: str) -> bool:
    from tests.test_sync_removed import _query

    return bool(_query(cfg, "SELECT ID FROM djmdContent WHERE ID = ?", content_id))


def test_a_rehearsal_of_other_write_code_differs_in_writes_and_is_refused(one_offered, monkeypatch):
    cfg = one_offered
    refused = _shown()
    _rehearsed(refused["run_id"])
    real = rehearsal_rule.fingerprint
    monkeypatch.setattr(rehearsal_rule, "fingerprint", lambda sources: real(sources) + "-changed")
    _decide(refused["run_id"], "session", _digest(refused))
    before = _every_table(cfg)

    out = failed(drive(["--run", refused["run_id"], *VERB]))

    assert out["cause"]["reason"] == rehearsal_verbs.REHEARSAL_REQUIRED
    assert out["cause"]["detail"]["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_WRITES
    assert _every_table(cfg) == before


def test_a_plan_that_offers_nothing_writes_nothing_and_rehearses_nothing(five_landed, monkeypatch):
    cfg = five_landed
    sunset(monkeypatch, "Held1", "New1", "Held2", "New2", "Held3")
    code, out = drive(VERB)
    assert code == int(ExitCode.OK), out
    before = _live(cfg)

    rehearsed = exited(drive(["--run", out["run_id"], *VERB, REHEARSE]), ExitCode.OK)

    assert [one["code"] for one in rehearsed["warnings"]] == [removed_cli.NOTHING_REHEARSED]
    assert _live(cfg) == before
    assert not list(rehearsal.volume_root(cfg).glob("*"))


def test_a_rehearsal_with_no_run_whose_gate_showed_a_plan_rehearses_nothing(one_offered, no_calls):
    cfg = one_offered
    before = _live(cfg)

    out = exited(drive([*VERB, REHEARSE]))

    assert [one["code"] for one in out["warnings"]] == [removed_cli.NOTHING_REHEARSED]
    assert _live(cfg) == before


def test_a_frozen_plan_that_is_not_the_one_the_gate_offers_is_refused(one_offered):
    refused = _shown()
    run_id = refused["run_id"]
    from cratekit.cli import gates

    state = gates.load(run_id)
    state.frozen[removed_cli.CONFIRM_GATE] = {
        **state.frozen[removed_cli.CONFIRM_GATE], removed_cli.FROZEN_DIGEST: "another",
    }
    gates.save(state)

    out = failed(drive(["--run", run_id, *VERB, REHEARSE]))

    assert out["cause"]["reason"] == "decision-stale"


def test_a_rehearsal_that_fails_keeps_and_names_its_area_and_the_gate_stays_refused(
    one_offered, monkeypatch
):
    cfg = one_offered
    refused = _shown()
    live = _live(cfg)

    def broken(*_args, **_kwargs):
        raise RuntimeError("a write that broke on the copy")

    real = removed.commit_removal
    monkeypatch.setattr(removed, "commit_removal", broken)
    out = failed(drive(["--run", refused["run_id"], *VERB, REHEARSE]))
    monkeypatch.setattr(removed, "commit_removal", real)

    kept = out["cause"]["detail"]["rehearsal_area"]
    assert kept and all(Path(one).exists() for one in kept)
    assert "kept at" in out["cause"]["message"]
    assert _live(cfg) == live
    sunset(monkeypatch, "New2", "Held2", "Held3")
    _decide(refused["run_id"], "session", _digest(refused))
    again = failed(drive(["--run", refused["run_id"], *VERB]))
    assert again["cause"]["reason"] == rehearsal_verbs.REHEARSAL_REQUIRED


def test_retire_and_rehearse_together_are_refused_with_nothing_read(one_offered, no_calls):
    cfg = one_offered
    before = _live(cfg)
    code, _out = drive([*VERB, "--retire", REHEARSE])
    assert code == int(ExitCode.USAGE)
    assert _live(cfg) == before


def test_the_plan_frozen_on_the_run_is_every_offered_row_under_the_gates_digest(one_offered):
    cfg = one_offered
    refused = _shown()
    from cratekit.cli import gates

    held = gates.load(refused["run_id"]).frozen[removed_cli.CONFIRM_GATE]

    assert held[removed_cli.FROZEN_DIGEST] == _digest(refused)
    assert list(held[removed_cli.FROZEN_ROWS]) == [_row(cfg, "New1")]
    assert json.loads(json.dumps(held)) == held


def test_every_offered_row_is_a_change_in_words():
    plan = removed.RemovedPlan(
        answers=(
            removed.Answer(answer=removed.OFFERED, why="", artist="Aster", title="Noon", content_id="7"),
            removed.Answer(answer=removed.KEPT, why="", artist="Aster", title="Dusk", content_id="8"),
        ),
        digest="d",
    )
    classified = removed_cli.classify(plan)
    assert (classified.adds, classified.changes) == (0, 1)
    assert classified.changed == ("takes Aster - Noon (7) out of the collection",)


def _one_rehearsal_that_also(monkeypatch, cfg: config.Config, stray) -> dict:
    """A rehearsal whose removal on the copy also does ``stray`` to something live."""
    refused = _shown()
    real = removed.commit_removal

    def stepping_out(*args, **kwargs):
        stray()
        return real(*args, **kwargs)

    monkeypatch.setattr(removed, "commit_removal", stepping_out)
    out = failed(drive(["--run", refused["run_id"], *VERB, REHEARSE]))
    monkeypatch.setattr(removed, "commit_removal", real)
    return out


def test_a_rehearsal_that_writes_the_live_library_state_is_refused_as_a_defect(
    one_offered, monkeypatch
):
    cfg = one_offered
    stray = config.library_state_dir(cfg) / "stray.json"

    out = _one_rehearsal_that_also(monkeypatch, cfg, lambda: stray.write_text("{}"))

    assert out["cause"]["reason"] == "internal-error"
    assert "live library state" in out["cause"]["message"] and "stray.json" in out["cause"]["message"]


def test_a_rehearsal_that_touches_a_music_file_it_removes_is_refused_as_a_defect(
    one_offered, monkeypatch
):
    cfg = one_offered
    music = Path(_folder_of(cfg, _row(cfg, "New1")))

    def touched() -> None:
        os.utime(music, ns=(1, 1))

    out = _one_rehearsal_that_also(monkeypatch, cfg, touched)

    assert out["cause"]["reason"] == "internal-error"
    assert f"the live folder {music.parent}" in out["cause"]["message"]


def test_a_rehearsal_with_no_backup_acknowledgment_is_refused_before_any_copy(one_offered):
    from cratekit.core import session

    cfg = one_offered
    refused = _shown()
    session.ack_path(cfg).unlink()
    root = rehearsal.volume_root(cfg)
    before = sorted(root.glob("*")) if root.exists() else []

    out = failed(drive(["--run", refused["run_id"], *VERB, REHEARSE]))

    assert out["cause"]["reason"] == "backup-acknowledgment-missing", out
    assert (sorted(root.glob("*")) if root.exists() else []) == before
