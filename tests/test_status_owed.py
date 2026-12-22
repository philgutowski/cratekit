"""``crate status --owed``: what is still owed, each with the command that clears it (U1188).

Every kind is read from the reader that already computes it, a source nobody
could read is an unreadable entry and a failed outcome, never a zero, a
module that is off is never read, and the verb writes nothing. Plain
``crate status`` is unchanged.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest

from cratekit.cli import gates, render, status_owed
from cratekit.core import config, convergence, jobs, review
from cratekit.core.exit_codes import ExitCode
from cratekit.core.private_store import StoreVersionMismatch, read_only
from cratekit.label import gate as genre_gate
from tests import _mounts
from tests.test_doctor import document_for
from tests.test_status_glance import (
    SCHEMA_PATH,
    _diagnostic,
    _tree,
    at_gate,
    backed_up,
    drive,
    problems,
)
from tests.test_status_glance import cfg as cfg  # noqa: PLC0414 - the fixture
from tests.test_status_glance import platform as platform  # noqa: PLC0414, F401 - autouse
from tests.test_sync_held_back import _held
from tests.test_sync_mark import _answered
from tests.test_sync_mark import fresh_cache as fresh_cache  # noqa: PLC0414, F401 - autouse
from tests.test_sync_mark import slim as slim  # noqa: PLC0414 - the fixture

OWED_SCHEMA_PATH = Path(__file__).resolve().parent / "schemas" / "status_owed.v1.json"


def owed_of(*extra: str) -> tuple[int, dict[str, Any], str]:
    """``status --owed``'s exit code, its envelope and its stderr."""
    code, out, err = drive(["--output", "json", "status", "--owed", *extra])
    envelope = json.loads(out)
    found = envelope["data"]["summary"]["owed"]
    schema = json.loads(OWED_SCHEMA_PATH.read_text())
    assert problems(found, schema, "owed") == [], found
    return code, envelope, err


def kinds(envelope: dict[str, Any]) -> list[dict[str, Any]]:
    return envelope["data"]["summary"]["owed"]


def _offer(store, queue: review.Queue, kind: str, n: int) -> review.Item:
    return review.offer(
        store, queue=str(queue), kind=kind, identity={"recording": f"made up {queue} {n}"},
        payload={"name": f"Made Up Artist - Made Up Title {n}"},
    )


def _hold(store, release: str) -> None:
    review.hold(
        store, queue=str(review.Queue.LABEL_RELEASE), kind=genre_gate.RELEASE_KIND,
        identity={"release_id": release}, payload={"title": f"Made Up Release {release}"},
        group="label-1", name="Made Up Label", reason="not the kind it is followed for",
        detail={}, run_id="",
    )


def _blocking(cfg: config.Config, *trees: str) -> None:
    convergence.write(cfg, convergence.ConvergenceState(trees=tuple(
        convergence.TreeConvergence(
            tree_id, unconverged=True, reason="a made up drift", since="2026-12-01T00:00:00+00:00"
        )
        for tree_id in trees
    )))


def _modules_off(cfg: config.Config, *names: str) -> config.Config:
    doc = document_for(Path(cfg.library.root))
    doc["modules"] = {name: False for name in names}
    config.save(config.from_dict(doc))
    config.reset_cache()
    return config.load()


# ── Empty ───────────────────────────────────────────────────────────────────


def test_an_empty_state_owes_nothing_and_says_so(cfg):
    backed_up(cfg)
    code, envelope, err = owed_of()
    assert code == 0, err
    assert kinds(envelope) == []
    assert envelope["outcome"] == "ok"
    _code, out, _err = drive(["status", "--owed"])
    assert "Nothing is owed" in out.splitlines()


def test_a_queue_never_made_is_not_created(cfg):
    backed_up(cfg)
    owed_of()
    assert not jobs.queue_path(cfg).exists() and not jobs.queue_path(cfg).parent.exists()
    assert not review.queue_path(cfg).exists() and not review.queue_path(cfg).parent.exists()


# ── Each kind ───────────────────────────────────────────────────────────────


def test_each_kind_carries_its_count_and_its_command(cfg):
    backed_up(cfg)
    pair = at_gate("sync.pair", "sync.pair.rekordbox")
    at_gate("profile.set", "profile.set.apply")
    _blocking(cfg, "tree-alpha", "tree-beta")
    with review.open_store(cfg) as store:
        _offer(store, review.Queue.VERSION_MATCH, "provider-candidate", 1)
        _offer(store, review.Queue.VERSION_MATCH, "provider-candidate", 2)
        _offer(store, review.Queue.FALLBACK_SOURCE, "fallback-candidate", 3)
        _hold(store, "rel-1")
    code, envelope, err = owed_of()
    assert code == 0, err
    by = {(one["kind"], one["command"]): one for one in kinds(envelope)}
    assert by[("pairs-waiting", f"crate run show {pair.run_id}")]["count"] == 1
    assert "sync.pair.rekordbox" in by[("pairs-waiting", f"crate run show {pair.run_id}")]["detail"]
    # Only the pair run: a run at another verb's gate is the glance's, not owed.
    assert [one for one in kinds(envelope) if one["kind"] == "pairs-waiting"] == [
        by[("pairs-waiting", f"crate run show {pair.run_id}")]
    ]
    resort = by[("resort-due", "crate route resort")]
    assert resort["count"] == 2 and "tree-alpha" in resort["detail"] and "tree-beta" in resort["detail"]
    assert by[("review-open", "crate review list --queue version-match")]["count"] == 2
    assert by[("review-open", "crate review list --queue fallback-source")]["count"] == 1
    assert by[("label-held", "crate label held")]["count"] == 1
    _code, out, _err = drive(["status", "--owed"])
    lines = out.splitlines()
    assert "Owed" in lines
    assert any(line.startswith("  resort-due (2): ") and line.endswith("; crate route resort")
               for line in lines), out


def test_the_account_gate_of_a_pair_run_is_owed_too(cfg):
    backed_up(cfg)
    pair = at_gate("sync.pair", "sync.pair.account")
    _code, envelope, _err = owed_of()
    assert [one["command"] for one in kinds(envelope)] == [f"crate run show {pair.run_id}"]


def test_a_resolved_item_and_a_disposed_tree_are_not_owed(cfg):
    backed_up(cfg)
    convergence.write(cfg, convergence.ConvergenceState(trees=(
        convergence.TreeConvergence(
            "tree-gone", unconverged=True, reason="a made up drift",
            since="2026-12-01T00:00:00+00:00",
            disposition=convergence.Disposition(
                actor="a-person", note="made up", on="2026-12-02T00:00:00+00:00"
            ),
        ),
    )))
    with review.open_store(cfg) as store:
        item = _offer(store, review.Queue.VERSION_MATCH, "provider-candidate", 1)
        review.resolve(store, item.item_id, review.Verdict.REJECTED, actor="a-person")
    _code, envelope, _err = owed_of()
    assert kinds(envelope) == []


def test_items_in_a_queue_this_build_does_not_declare_are_counted_not_lost(cfg):
    backed_up(cfg)
    with review.open_store(cfg) as store:
        item = _offer(store, review.Queue.VERSION_MATCH, "provider-candidate", 1)
        store.conn.execute(
            "UPDATE review_items SET queue = 'a-queue-from-a-later-build' WHERE item_id = ?",
            (item.item_id,),
        )
    _code, envelope, _err = owed_of()
    assert [(one["count"], one["command"]) for one in kinds(envelope)] == [(1, "crate review list")]


def test_a_held_back_playlist_owes_its_rows_and_the_next_pass_clears_them(slim, monkeypatch):
    xml = _held(slim, monkeypatch, "101", "102")
    _answered(xml)
    # The root is the recorded volume, so its records are believed (U980).
    _mounts.recorded_volume(monkeypatch, Path(slim.library.root), slim.library.volume_id)
    roots = (Path(os.environ["HOME"]), slim.library.root)
    before = _tree(*roots)
    code, envelope, err = owed_of()
    # An existing queue is read through a connection that cannot write.
    assert _tree(*roots) == before
    assert code == 0, err
    (held,) = [one for one in kinds(envelope) if one["kind"] == "held-back"]
    # Both tracks pass A's job did not find, as the next listing joins them.
    assert held["count"] == 2 and held["command"] == "crate sync land"
    assert "1 playlist(s)" in held["detail"]


# ── A module that is off ────────────────────────────────────────────────────


def test_the_labels_module_off_gives_no_entry_and_reads_no_hold(cfg, monkeypatch):
    backed_up(cfg)
    with review.open_store(cfg) as store:
        _hold(store, "rel-1")
    _modules_off(cfg, "labels")

    def never(_cfg):
        raise AssertionError("the label holds were read with the labels module off")

    monkeypatch.setattr(status_owed, "label_held", never)
    code, envelope, err = owed_of()
    assert code == 0, err
    assert [one for one in kinds(envelope) if one["kind"] == "label-held"] == []


# ── Unreadable ──────────────────────────────────────────────────────────────


def _unread(envelope: dict[str, Any], kind: str) -> dict[str, Any]:
    (entry,) = [one for one in kinds(envelope) if one["kind"] == kind]
    assert "count" not in entry and entry["unreadable"], entry
    assert envelope["outcome"] == "failed"
    assert envelope["cause"]["reason"] == "status-owed-unreadable"
    assert kind in envelope["cause"]["message"]
    return entry


def test_an_unreadable_review_store_is_said_never_zero(cfg):
    backed_up(cfg)
    path = review.queue_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"this is not a database at all, and is long enough to say so" * 4)
    code, envelope, _err = owed_of()
    assert code == int(ExitCode.PRECONDITION)
    _unread(envelope, "review-open")
    _unread(envelope, "label-held")
    # A failed run renders on stderr, as every refusal does.
    _code, _out, err = drive(["status", "--owed"])
    assert any(line.startswith("  review-open: could not be read: ") for line in err.splitlines())
    assert "Nothing is owed" not in err


def test_an_unreadable_convergence_record_is_said_never_zero(cfg):
    backed_up(cfg)
    path = convergence.path_for(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json")
    code, envelope, _err = owed_of()
    assert code == int(ExitCode.PRECONDITION)
    _unread(envelope, "resort-due")


def test_an_unreadable_run_record_is_said_never_zero(cfg):
    backed_up(cfg)
    gates.run_dir().mkdir(parents=True, exist_ok=True)
    gates.run_path("damaged").write_text("{not json")
    code, envelope, _err = owed_of()
    assert code == int(ExitCode.PRECONDITION)
    assert "damaged" in _unread(envelope, "pairs-waiting")["unreadable"]


def test_an_unreadable_job_queue_is_said_never_zero(cfg):
    backed_up(cfg)
    path = jobs.queue_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"not a database at all, sixteen bytes and more" * 4)
    code, envelope, _err = owed_of()
    assert code == int(ExitCode.PRECONDITION)
    _unread(envelope, "held-back")


def test_a_queue_another_build_wrote_is_refused_not_read(tmp_path):
    import sqlite3

    path = tmp_path / "queue.sqlite"
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE queue_schema (version INTEGER)")
    conn.execute("INSERT INTO queue_schema VALUES (99)")
    conn.commit()
    conn.close()
    with pytest.raises(StoreVersionMismatch):
        read_only(path, version_table="queue_schema", version=jobs.SCHEMA_VERSION)
    assert read_only(tmp_path / "absent.sqlite", version_table="queue_schema", version=1) is None
    assert not (tmp_path / "absent.sqlite").exists()


def test_a_read_only_store_refuses_a_write(cfg):
    with review.open_store(cfg):
        pass
    store = review.read_store(cfg)
    assert store is not None
    with store, pytest.raises(Exception, match="readonly"):
        store.conn.execute("DELETE FROM review_items")


# ── Reads only, and plain status unchanged ─────────────────────────────────


def test_the_owed_list_writes_nothing(cfg):
    backed_up(cfg)
    at_gate("sync.pair", "sync.pair.rekordbox")
    _blocking(cfg, "tree-alpha")
    with review.open_store(cfg) as store:
        _offer(store, review.Queue.VERSION_MATCH, "provider-candidate", 1)
        _hold(store, "rel-1")
    roots = (Path(os.environ["HOME"]), cfg.library.root)
    runs_before = sorted(gates.run_dir().iterdir())
    before = _tree(*roots)
    owed_of()
    assert _tree(*roots) == before
    assert sorted(gates.run_dir().iterdir()) == runs_before
    assert not jobs.queue_path(cfg).exists()


def test_plain_status_carries_no_owed_key_and_its_glance_is_unchanged(cfg):
    backed_up(cfg)
    _blocking(cfg, "tree-alpha")
    code, out, err = drive(["--output", "json", "status"])
    assert code == 0, err
    data = json.loads(out)["data"]
    assert "owed" not in data["summary"]
    glance_schema = json.loads(SCHEMA_PATH.read_text())
    assert problems(data["summary"]["glance"], glance_schema) == []
    _code, owed_out, _err = drive(["--output", "json", "status", "--owed"])
    owed_data = json.loads(owed_out)["data"]
    assert owed_data["summary"]["glance"].keys() == data["summary"]["glance"].keys()
    assert owed_data["checks"] == data["checks"]
    _code, text, _err = drive(["status"])
    assert "Owed" not in text.splitlines() and "Nothing is owed" not in text


def test_the_owed_lines_render_only_from_the_payload():
    assert render.render_owed(_diagnostic({"summary": {}})) == []
    assert render.render_owed(_diagnostic({"summary": {"owed": []}})) == ["", "Nothing is owed"]
    shown = render.render_owed(_diagnostic({"summary": {"owed": [
        {"kind": "label-held", "count": 3, "detail": "three held", "command": "crate label held"},
        {"kind": "resort-due", "unreadable": "OSError: no"},
    ]}}))
    assert shown == [
        "", "Owed", "  label-held (3): three held; crate label held",
        "  resort-due: could not be read: OSError: no",
    ]


def test_a_held_job_whose_reports_cannot_be_read_is_said_never_left_out(cfg, monkeypatch):
    from types import SimpleNamespace

    from cratekit.intake import missing_cli

    backed_up(cfg)
    with jobs.open_store():
        pass
    unread = missing_cli.Held(rows=(), unread=((SimpleNamespace(job_id="job-made-up"), "gone"),))
    monkeypatch.setattr(missing_cli, "held_back", lambda *_a, **_k: unread)
    code, envelope, _err = owed_of()
    assert code == int(ExitCode.PRECONDITION)
    assert "job-made-up" in _unread(envelope, "held-back")["unreadable"]


@pytest.mark.parametrize("platform", _mounts.PLATFORM_SHAPES, indirect=True)
def test_an_absent_library_volume_is_unreadable_never_nothing_owed(cfg, platform):
    """Review round one: the volume's records read empty when the volume is away."""
    backed_up(cfg)
    _blocking(cfg, "tree-alpha")
    with review.open_store(cfg) as store:
        _offer(store, review.Queue.VERSION_MATCH, "provider-candidate", 1)
        _hold(store, "rel-1")
    _code, envelope, _err = owed_of()
    assert {one["kind"] for one in kinds(envelope)} == {"resort-due", "review-open", "label-held"}
    root = cfg.library.root
    root.rename(root.with_name("ejected"))
    code, envelope, err = owed_of()
    assert code == int(ExitCode.PRECONDITION)
    for kind in ("resort-due", "review-open", "held-back", "label-held"):
        assert "could not establish that the volume is there" in _unread(envelope, kind)["unreadable"]
    _code, out, err = drive(["status", "--owed"])
    assert "Nothing is owed" not in out + err
