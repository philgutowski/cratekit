"""U25: ``analyze.vocals`` scores Camelot-prefixed files. ``analyze.run`` still skips them."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import shutil
import sys
import types
from pathlib import Path

import numpy as np
import pytest

import cratekit.analysis
from cratekit import cli
from cratekit.analysis import artifacts, vocals
from cratekit.analysis import cli as analysis_cli
from cratekit.cli import handlers, registry, tail
from cratekit.cli import jobs as cli_jobs
from cratekit.core import config, discovery, jobs, profiles, tags
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.modules import extras
from cratekit.vocals import cli as vocals_cli
from tests._containers import synth_container
from tests._sync_builders import exited, failed
from tests.cli_drive import drive
from tests.test_analysis import _FakeModel
from tests.test_config import valid_data
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414


@pytest.fixture
def cfg(tmp_path, monkeypatch) -> config.Config:
    library = tmp_path / "library"
    (library / "Music").mkdir(parents=True)
    (library / "db").mkdir(parents=True)
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(library))
    built = config.from_dict(valid_data(library, profile={"name": "full"}))
    config.save(built)
    config.reset_cache()
    return built


@pytest.fixture(scope="module")
def silence(tmp_path_factory) -> Path:
    return synth_container(tmp_path_factory.mktemp("silence"), ".flac")


@pytest.fixture
def folder(tmp_path) -> Path:
    out = tmp_path / "downloads"
    out.mkdir()
    return out


@pytest.fixture(autouse=True)
def unbound(monkeypatch):
    monkeypatch.setattr(vocals, "_VOCAL_LOADER", None)
    monkeypatch.setattr(vocals, "_VOCAL_MODEL", None)
    monkeypatch.setattr(vocals, "_VOCAL_FAILED", False)
    monkeypatch.setattr(vocals, "_DECODER", None)


def nest(folder: Path, silence: Path, relative: str, **fields) -> Path:
    """The silent file at ``relative`` under ``folder``, tagged ``fields``; its item id."""
    path = folder / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(silence, path)
    if fields:
        assert tags.write_tags(path, fields), f"the fixture could not tag {relative}"
    return path


def place(folder: Path, silence: Path, name: str, **fields) -> Path:
    """``nest`` at the top of ``folder``, as ``name.flac``."""
    return nest(folder, silence, f"{name}.flac", **fields)


def voiced(samples: int = 16000, level: float = 0.2):
    return lambda path: np.full(samples, level, dtype=np.float32)


def bind_scoring(monkeypatch, *, decoder=None, loader=None):
    monkeypatch.setattr(vocals, "_VOCAL_LOADER", loader if loader is not None else _FakeModel)
    monkeypatch.setattr(vocals, "_DECODER", decoder if decoder is not None else voiced())


def _vocals_jobs(store) -> list:
    key = registry.entry("analyze.vocals").handler_key
    return [job for job in jobs.list_jobs(store) if job.handler_key == key]


def vocals_job():
    with jobs.open_store() as store:
        held = _vocals_jobs(store)
    assert len(held) == 1, f"expected exactly one analyze.vocals job, found {len(held)}"
    return held[0]


def resume_argv(job_id: str) -> list[str]:
    with jobs.open_store() as store:
        return cli_jobs.argv_for(jobs.get(store, job_id))


def item_states(job_id: str) -> dict[str, jobs.ItemState]:
    with jobs.open_store() as store:
        return {item.item_id: item.state for item in jobs.items(store, job_id)}


def item_causes(job_id: str) -> dict[str, str]:
    with jobs.open_store() as store:
        return {
            item.item_id: item.cause.reason
            for item in jobs.items(store, job_id)
            if item.cause is not None
        }


def _vocals(folder: Path, *flags: str) -> tuple[int, dict]:
    return drive(["analyze", "vocals", str(folder), *flags])


def _resumed(job_id: str) -> dict:
    """The resume of ``job_id``, which must exit OK."""
    return exited(drive(resume_argv(job_id)))


def _reports(cfg, job_id: str) -> dict[str, dict]:
    return {report["item"]: report for report in artifacts.committed(cfg, job_id)}


def _no_jobs() -> None:
    with jobs.open_store() as store:
        assert jobs.list_jobs(store) == ()


def _linked(folder: Path, silence: Path, tmp_path: Path) -> None:
    """A folder outside ``folder`` holding a file, linked in as ``linked``."""
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    shutil.copy2(silence, elsewhere / "other.flac")
    (folder / "linked").symlink_to(elsewhere, target_is_directory=True)


def _skipped_a_link(envelope: dict) -> bool:
    return any(w["code"] == "linked-folder-skipped" for w in envelope["warnings"])


def test_the_vocals_key_resolves_to_a_worker_that_is_not_the_run_worker():
    assert handlers.is_known("analyze.vocals")
    assert handlers.resolve("analyze.vocals") is not handlers.resolve("analyze.run")
    assert handlers.resolve("analyze.vocals") is not handlers.resolve("analyze.restamp")


def test_a_prefixed_file_is_scored_by_analyze_vocals_and_not_skipped(
    cfg, folder, silence, monkeypatch
):
    """R-277. The head is the resume marker for ``analyze.run``, not for this verb."""
    prefixed = place(folder, silence, "08A - 124 - done")
    bind_scoring(monkeypatch)
    exited(_vocals(folder))
    job = vocals_job()
    _resumed(job.job_id)
    assert set(item_states(job.job_id).values()) == {jobs.ItemState.DONE}

    assert prefixed.name == "08A - 124 - done.flac", "a vocals restamp renames nothing"
    assert tags.read_vox_from_file(prefixed) is not None
    assert tags.read_vox_from_file(prefixed) > 0
    assert tags.read_voxgender_from_file(prefixed) == "M"
    reports = _reports(cfg, job.job_id)
    assert reports["08A - 124 - done.flac"]["status"] == "scored"
    assert reports["08A - 124 - done.flac"]["written"] is True


def test_a_file_finalized_with_no_voxlevel_is_scored_once_the_model_is_bound(
    cfg, folder, silence, monkeypatch
):
    """The R-277 cost: analyzed without the model, then scored by this verb."""
    finalized = place(folder, silence, "08A - 124 - a")
    assert tags.read_vox_from_file(finalized) is None
    bind_scoring(monkeypatch)
    _vocals(folder)
    _resumed(vocals_job().job_id)
    assert tags.read_vox_from_file(finalized) is not None
    assert tags.read_vox_from_file(finalized) > 0
    assert tags.read_tag(finalized, "initialkey") is None, (
        "this verb writes vocal tags only, never a key or a rename"
    )


def test_analyze_run_still_skips_a_prefixed_file(cfg, folder, silence, monkeypatch):
    """Resume is not broken: the run worker still treats the head as finished."""
    from tests.test_analysis_workers import bind_scoring as bind_run
    from tests.test_analysis_workers import detector

    place(folder, silence, "08A - 124 - done")
    head = detector()
    bind_run(monkeypatch, detect_=head)
    drive(["analyze", "run", "--queue-only", str(folder)])
    with jobs.open_store() as store:
        held = [job for job in jobs.list_jobs(store) if job.handler_key == "analyze.run"]
    assert len(held) == 1
    _resumed(held[0].job_id)
    assert head.seen == []
    reports = _reports(cfg, held[0].job_id)
    assert reports["08A - 124 - done.flac"]["status"] == "skipped-prefixed"


def test_a_missing_vocals_extra_names_the_install_command():
    def importer(name: str):
        raise ImportError("torch is not installed", name="torch")

    entry = registry.entry("analyze.vocals")
    parser = cli.build_parser([entry], membership=profiles.resolve("full"), importer=importer)
    help_text = io.StringIO()
    with contextlib.redirect_stdout(help_text), pytest.raises(SystemExit):
        parser.parse_args(["analyze", "--help"])
    assert "requires the 'vocals' extra" in " ".join(help_text.getvalue().split())

    args = parser.parse_args(["analyze", "vocals"])
    assert args._stub is not None
    cause = cli._stub_cause(args._entry, args._stub)
    assert cause.code is ExitCode.MODULE_UNAVAILABLE
    assert cause.detail["install"] == extras.install_command("vocals")


def test_help_still_lists_other_verbs_when_the_vocals_extra_is_blocked(cfg, monkeypatch):
    del cfg

    class Blocker:
        def find_spec(self, name, path=None, target=None):
            if name.split(".")[0] in {"torch", "panns_inference"}:
                raise ImportError(f"blocked: {name}", name=name)
            return None

    monkeypatch.setattr(sys, "meta_path", [Blocker(), *sys.meta_path])
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        code, _, _ = _drive_help(["--help"])
    assert code == 0
    assert "crate" in printed.getvalue()
    assert "analyze" in printed.getvalue()


def _drive_help(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = cli.run(argv, stdout=out, stderr=err)
    return code, out.getvalue(), err.getvalue()


def test_a_slim_worker_refuses_at_the_queue_rather_than_reporting_done(
    cfg, folder, silence, monkeypatch
):
    """A real slim process; availability is patched since the venv may carry the extra (R-370)."""
    monkeypatch.setattr(
        vocals, "missing_requirement", lambda: "the 'vocals' extra is not installed here"
    )
    place(folder, silence, "track")
    cause = failed(_vocals(folder))["cause"]
    assert cause["reason"] == "module-extras-missing"
    assert cause["detail"]["install"] == extras.install_command("vocals")
    _no_jobs()


def test_a_missing_checkpoint_is_refused_at_the_queue_and_named(
    cfg, folder, silence, monkeypatch, tmp_path
):
    """A job that could score nothing is not filed, and the message names the file."""
    labels = tmp_path / "class_labels_indices.csv"
    labels.write_text("index,mid,display_name\n", encoding="utf-8")
    monkeypatch.setattr(vocals, "LABELS", labels)
    monkeypatch.setattr(vocals, "CHECKPOINT", tmp_path / "absent.pth")
    monkeypatch.setitem(sys.modules, "torch", types.ModuleType("torch"))
    monkeypatch.setitem(sys.modules, "panns_inference", types.ModuleType("panns_inference"))
    place(folder, silence, "track")
    cause = failed(_vocals(folder))["cause"]
    assert cause["reason"] == "module-extras-missing"
    assert "absent.pth" in cause["detail"]["missing"]
    assert "absent.pth" in cause["message"]
    _no_jobs()


def test_an_unchanged_score_is_not_rewritten(cfg, folder, silence, monkeypatch):
    bind_scoring(monkeypatch)
    track = place(folder, silence, "08A - 124 - steady")
    _vocals(folder)
    drive(resume_argv(vocals_job().job_id))
    before = track.stat().st_mtime_ns
    _vocals(folder)
    with jobs.open_store() as store:
        second = max(_vocals_jobs(store), key=lambda job: job.created)
    code, _ = drive(resume_argv(second.job_id))
    assert code == int(ExitCode.OK)
    report = artifacts.committed(cfg, second.job_id)[0]
    assert report["status"] == "unchanged" and report["written"] is False
    assert track.stat().st_mtime_ns == before


def test_an_oversize_track_is_refused_by_the_restamp_verb_and_keeps_its_tags(
    cfg, folder, silence, monkeypatch
):
    """U92, R-408: the cap lowered to a byte; ``tests/test_analysis_workers.py`` pins its value."""
    track = place(folder, silence, "a live set", voxlevel=7, voxgender="F")
    bind_scoring(monkeypatch)
    monkeypatch.setattr(vocals, "VOCAL_MAX_BYTES", 1)
    exited(_vocals(folder))
    job = vocals_job()
    resumed = _resumed(job.job_id)
    assert set(item_states(job.job_id).values()) == {jobs.ItemState.DONE}

    report = artifacts.committed(cfg, job.job_id)[0]
    assert report["status"] == "inactive"
    assert report["vocal_reason"] == vocals.REASON_AUDIO_TOO_LARGE
    assert report["written"] is False
    assert report["voxlevel"] is None, "a track the model never heard is not a zero"
    assert resumed["data"]["progress"]["analysis"]["by_vocal_reason"] == {
        vocals.REASON_AUDIO_TOO_LARGE: 1
    }
    assert resumed["warnings"] == [], "no install makes this file decodable"
    assert tags.read_vox_from_file(track) == 7, "the tag already on the file was kept"
    assert tags.read_voxgender_from_file(track) == "F"


def test_a_folder_with_no_audio_queues_nothing(cfg, folder):
    assert exited(_vocals(folder))["data"]["state"] == "no-audio"
    _no_jobs()


def test_owed_by_unit_no_longer_lists_25():
    path = Path(__file__).resolve().parent.parent / "scripts" / "board.py"
    spec = importlib.util.spec_from_file_location("board_under_test_u25", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert 25 not in module.owed_by_unit()
    assert registry.entry("analyze.vocals").planned_in is None
    assert registry.entry("metadata.mytags-vocals").planned_in is None


@pytest.mark.parametrize(
    ("layout", "flags", "items"),
    [
        # R-376 itself: 343 leaf folders and about 7.7 hours become one invocation.
        pytest.param(
            ["house/a.flac", "techno/deep/b.flac", "top.flac"], ["--recursive"],
            ["house/a.flac", "techno/deep/b.flac", "top.flac"], id="recursive-every-file-once",
        ),
        # The default is unchanged, so an existing job and an existing resume are too.
        pytest.param(["top.flac", "house/a.flac"], [], ["top.flac"], id="one-level-by-default"),
        # ``job_items`` is keyed ``(job_id, item_id)``, so bare names would collide.
        pytest.param(
            ["house/track.flac", "techno/track.flac"], ["--recursive"],
            ["house/track.flac", "techno/track.flac"], id="one-name-in-two-folders",
        ),
        pytest.param(
            ["house/track.flac", "house/._track.flac", ".Trashes/deleted.flac"], ["--recursive"],
            ["house/track.flac"], id="no-sidecar-or-dot-directory",
        ),
    ],
)
def test_a_vocals_pass_queues_each_file_its_walk_finds_in_sorted_order(
    cfg, folder, silence, monkeypatch, layout, flags, items
):
    bind_scoring(monkeypatch)
    for relative in layout:
        nest(folder, silence, relative)
    exited(_vocals(folder, *flags))
    job = vocals_job()
    assert sorted(item_states(job.job_id)) == items
    assert job.payload["recursive"] is bool(flags)


def test_a_recursive_vocals_pass_scores_the_nested_file_the_item_names(
    cfg, folder, silence, monkeypatch
):
    bind_scoring(monkeypatch)
    nested = nest(folder, silence, "house/deep/a.flac")
    _vocals(folder, "--recursive")
    job = vocals_job()
    _resumed(job.job_id)
    assert set(item_states(job.job_id).values()) == {jobs.ItemState.DONE}
    assert tags.read_vox_from_file(nested) is not None
    assert _reports(cfg, job.job_id)["house/deep/a.flac"]["path"] == str(nested)


def test_a_nested_file_deleted_after_the_vocals_queue_refuses_that_item_only(
    cfg, folder, silence, monkeypatch
):
    bind_scoring(monkeypatch)
    kept = nest(folder, silence, "house/kept.flac")
    doomed = nest(folder, silence, "techno/doomed.flac")
    _vocals(folder, "--recursive")
    job = vocals_job()
    doomed.unlink()
    code, _ = drive(resume_argv(job.job_id))

    assert code != int(ExitCode.OK), "a failed item is not a clean run"
    assert item_states(job.job_id) == {
        "house/kept.flac": jobs.ItemState.DONE,
        "techno/doomed.flac": jobs.ItemState.FAILED,
    }
    assert item_causes(job.job_id) == {"techno/doomed.flac": "source-missing"}
    assert tags.read_vox_from_file(kept) is not None


def test_a_recursive_vocals_pass_says_which_linked_folders_it_did_not_walk(
    cfg, folder, silence, tmp_path, monkeypatch
):
    bind_scoring(monkeypatch)
    nest(folder, silence, "house/track.flac")
    _linked(folder, silence, tmp_path)
    queued = exited(_vocals(folder, "--recursive"))
    assert sorted(item_states(vocals_job().job_id)) == ["house/track.flac"]
    assert _skipped_a_link(queued), queued


def test_a_vocals_item_that_would_leave_the_frozen_folder_is_refused(cfg, folder):
    """``Path("/library") / "/etc/passwd"`` is ``/etc/passwd``, silently."""

    class Escaping:
        item_id = "../../etc/passwd"

    class Job:
        payload = {"folder": str(folder), "recursive": True}

    with pytest.raises(CratekitError) as raised:
        vocals_cli._folder_and_path(Job(), Escaping())
    assert raised.value.cause.reason == "internal-error"


def test_the_two_queued_verbs_share_one_walker(cfg):
    """The second copy of the scan is gone, which is why it cannot drift again."""
    assert not hasattr(vocals_cli, "_audio_in"), (
        "the vocals module grew its own scan back; there is one walker and it is "
        "cratekit.core.discovery"
    )
    # Both reach it through ``core.jobs``, its listed home (U331), and neither
    # holds the walker's module or a name of it under a name of its own.
    for verb in (analysis_cli, vocals_cli):
        assert not hasattr(verb, "discovery")
        assert not {"scan_audio", "frozen_walk", "item_path"} & set(vars(verb))
    assert jobs.scan_audio is discovery.scan_audio
    assert jobs.frozen_walk is discovery.frozen_walk
    assert jobs.item_path is discovery.item_path


def test_the_vocals_resume_repeats_what_the_walk_left_out(
    cfg, folder, silence, tmp_path, monkeypatch
):
    bind_scoring(monkeypatch)
    nest(folder, silence, "house/track.flac")
    _linked(folder, silence, tmp_path)
    _vocals(folder, "--recursive")
    job = vocals_job()
    assert job.payload["skipped_links"] == ["linked"]
    resumed = _resumed(job.job_id)
    assert _skipped_a_link(resumed), resumed


def test_a_one_level_vocals_resume_says_nothing_about_a_walk_it_never_did(
    cfg, folder, silence, monkeypatch
):
    bind_scoring(monkeypatch)
    place(folder, silence, "top")
    _vocals(folder)
    assert [w["code"] for w in _resumed(vocals_job().job_id)["warnings"]] == []


def test_unscored_queues_a_headed_file_with_no_score_and_leaves_the_rest_alone(
    cfg, folder, silence, monkeypatch
):
    """Only a finalized file with no voxlevel is queued."""
    finalized = place(folder, silence, "08A - 124 - finalized")
    scored = place(folder, silence, "09A - 125 - scored", voxlevel=40)
    fresh = place(folder, silence, "fresh")
    bind_scoring(monkeypatch)
    exited(_vocals(folder, "--unscored"))
    job = vocals_job()
    assert set(item_states(job.job_id)) == {finalized.name}
    assert job.payload["unscored"] is True

    _resumed(job.job_id)
    assert tags.read_vox_from_file(finalized) is not None
    assert tags.read_vox_from_file(scored) == 40, "a file carrying a score is left alone"
    assert tags.read_vox_from_file(fresh) is None, "a file with no head is the run's to analyse"


def test_unscored_over_a_folder_whose_headed_files_all_carry_a_score_queues_nothing(
    cfg, folder, silence, monkeypatch
):
    place(folder, silence, "08A - 124 - scored", voxlevel=12)
    place(folder, silence, "unheaded")
    bind_scoring(monkeypatch)
    envelope = exited(_vocals(folder, "--unscored"))
    assert envelope["outcome"] == "no_op"
    assert envelope["data"]["state"] == "none-unscored"
    with jobs.open_store() as store:
        assert not _vocals_jobs(store)


def test_unscored_reads_the_head_by_the_rule_analyze_run_skips_by(cfg, folder, silence):
    """One rule: the run's own resume marker, the configured lossy marker included."""
    headed = place(folder, silence, "08A - 124 - a")
    loose = place(folder, silence, "08A - a")
    marked = place(folder, silence, "marked", analyzed="1")
    assert analysis_cli.already_measured(headed, cfg)
    assert not analysis_cli.already_measured(loose, cfg)
    assert analysis_cli.already_measured(marked, cfg), "the mark a run since U343 writes"


def test_unscored_queues_a_file_the_run_marked_with_no_score_and_leaves_the_rest(
    cfg, folder, silence, monkeypatch
):
    """U343: a run since U343 leaves its mark and no head, so the rescore selects by the mark."""
    finalized = place(folder, silence, "finalized", analyzed="1")
    scored = place(folder, silence, "scored", analyzed="1", voxlevel=40)
    fresh = place(folder, silence, "fresh")
    bind_scoring(monkeypatch)
    exited(_vocals(folder, "--unscored"))
    job = vocals_job()
    assert set(item_states(job.job_id)) == {finalized.name}
    _resumed(job.job_id)
    assert tags.read_vox_from_file(finalized) is not None
    assert tags.read_vox_from_file(scored) == 40
    assert tags.read_vox_from_file(fresh) is None, "a file not measured is the run's to analyse"


def _chain():
    return tail.Chain(
        progress=None, namespace="test.chain", title="test chain", steps=tail.STEPS,
        origin=("test",), again="run it again",
    )


def test_the_tails_rescore_scores_a_headed_file_with_no_score_and_leaves_a_scored_one(
    cfg, folder, silence, monkeypatch
):
    """U181: the analyze step scores a file with no voxlevel and leaves a scored one."""
    finalized = place(folder, silence, "08A - 124 - finalized")
    scored = place(folder, silence, "09A - 125 - scored", voxlevel=40)
    bind_scoring(monkeypatch)
    chain = _chain()

    tail.rescore(chain, folder, cfg, unable=None)

    assert tags.read_vox_from_file(finalized) is not None
    assert tags.read_vox_from_file(scored) == 40
    (row,) = [c for c in chain.checks if c["key"] == "test.chain.rescore"]
    assert row["status"] == "ok" and "the 1 staged file(s)" in row["detail"]
    assert chain.summary["vocal_rescore"] == 1
    job = vocals_job()
    assert job.state is jobs.JobState.SUCCEEDED
    assert set(item_states(job.job_id)) == {finalized.name}
    assert chain.summary["commands"] == [
        ["crate", "analyze", "vocals", "--unscored", str(folder)],
        ["crate", "analyze", "vocals", str(folder), "--job", job.job_id],
    ]


def test_the_tails_rescore_asks_nothing_of_a_model_that_cannot_score(cfg, folder, silence):
    place(folder, silence, "08A - 124 - finalized")
    chain = _chain()
    tail.rescore(chain, folder, cfg, unable="the 'vocals' extra is not installed here")
    assert chain.summary["commands"] == []
    (row,) = chain.checks
    assert row["status"] == "info" and "extra is not installed" in row["detail"]
    assert chain.summary["vocal_rescore"] == "skipped"


def test_the_tails_rescore_replaces_a_stale_vocals_job_over_the_folder(
    cfg, folder, silence, monkeypatch
):
    """Like every tail step: a job queued over the folder earlier is cancelled."""
    place(folder, silence, "08A - 124 - finalized")
    bind_scoring(monkeypatch)
    _vocals(folder)
    stale = vocals_job()
    chain = _chain()
    tail.rescore(chain, folder, cfg, unable=None)
    with jobs.open_store() as store:
        assert jobs.get(store, stale.job_id).state is jobs.JobState.CANCELLED
    assert chain.summary["replaced"] == [{"step": "analyze", "job_id": stale.job_id}]


def test_the_tail_spells_the_vocals_verb_and_flag_as_the_verb_declares_them():
    assert registry.entry(tail.VOCALS_VERB).path == tail.VOCALS_WORDS
    assert tail.VOCALS_UNSCORED == vocals_cli.UNSCORED


def test_the_probe_names_a_missing_extra_as_the_extra(monkeypatch):
    """U181. A torch that will not import is the extra, which a reinstall mends."""
    monkeypatch.setitem(sys.modules, "torch", None)
    kind, said = vocals.requirement()
    assert kind == vocals.MISSING_EXTRA
    assert said == vocals.missing_requirement()
    assert "'vocals' extra" in said


def test_the_probe_names_missing_model_files_as_files(monkeypatch, tmp_path):
    """The extra imports and the label table is absent: no reinstall places it."""
    monkeypatch.setitem(sys.modules, "torch", types.ModuleType("torch"))
    monkeypatch.setitem(sys.modules, "panns_inference", types.ModuleType("panns_inference"))
    monkeypatch.setattr(vocals, "LABELS", tmp_path / "absent.csv")
    kind, said = vocals.requirement()
    assert kind == vocals.MISSING_FILES
    assert "label table" in said and "'vocals' extra" not in said


def test_a_bound_loader_is_asked_for_before_the_models_module_is_imported(monkeypatch):
    """With a loader bound, main never imports the module holding the default one, so a
    machine where it cannot load still scores through the bound one."""
    monkeypatch.setattr(vocals, "loader_bound", lambda: True)
    # None in ``sys.modules`` makes the import raise, as a module that cannot load would;
    # the package attribute an earlier test's import left goes too, or the import reads it.
    monkeypatch.delattr(cratekit.analysis, "vocal", raising=False)
    monkeypatch.setitem(sys.modules, "cratekit.analysis.vocal", None)
    vocals_cli._bind_defaults()


def test_the_one_test_takes_a_bound_loader_as_able(monkeypatch):
    monkeypatch.setattr(vocals, "missing_requirement", lambda: "missing")
    assert vocals.unavailable() == "missing"
    monkeypatch.setattr(vocals, "_VOCAL_LOADER", lambda: object())
    assert vocals.unavailable() is None


def test_a_rescore_job_that_does_not_succeed_ends_the_chain_at_the_analyze_step(
    cfg, folder, silence, monkeypatch
):
    """A score that cannot be written fails the job, and the landing is never planned."""
    place(folder, silence, "08A - 124 - finalized")
    bind_scoring(monkeypatch)
    monkeypatch.setattr(tags, "write_tags", lambda _path, _fields: False)
    chain = _chain()
    with pytest.raises(tail.Stop) as stopped:
        tail.rescore(chain, folder, cfg, unable=None)
    assert stopped.value.step == tail.ANALYZE
    assert not [c for c in chain.checks if c["status"] == "ok"]


def test_a_level_the_model_scores_again_no_longer_names_rekordbox(cfg, folder, silence, monkeypatch):
    """U973: the model's level written over rekordbox's takes ``voxdetector`` off, so the
    level is held to the model's cut; ``analyze adopt`` takes rekordbox's back."""
    from cratekit.write import metadata_cli

    bind_scoring(monkeypatch)
    track = place(folder, silence, "08A - 124 - adopted")
    assert tags.write_tags(track, {"voxlevel": "12", "voxdetector": "rekordbox"})
    exited(_vocals(folder))
    job = vocals_job()
    _resumed(job.job_id)

    level, detector = metadata_cli.read_vocal_level(track)
    assert level is not None and level > 0 and detector is None
    assert _reports(cfg, job.job_id)["08A - 124 - adopted.flac"]["written"] is True
