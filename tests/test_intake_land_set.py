"""``crate intake land-set`` takes identified sets to their landing gates, each its own batch (U1135).

Real but for the tail and the landing: the set jobs, ``intake missing`` and
the download run for real over the fake adapter, and the tail, the landing
and the backfill stand in through ``cratekit.cli.tail.dispatch``, still
queueing and driving real jobs over the folder each step names.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest

from cratekit.acquire import cli as acquire_cli
from cratekit.acquire import match
from cratekit.cli import jobs as cli_jobs
from cratekit.cli import land_set, registry
from cratekit.cli import tail as tail_chain
from cratekit.core import config, jobs, rb_writer, review, tags
from cratekit.core.cause import Cause, Remediation
from cratekit.core.exit_codes import ExitCode, Remedy
from cratekit.intake import cli as intake_cli
from cratekit.intake import set_playlist
from tests._sync_builders import exited
from tests.acquire_fakes import Landing, wav_bytes
from tests.cli_drive import drive
from tests.intake.test_workers import owned
from tests.test_sync_land import Tail, _gate, _machine, _ok, _refused

ENTRY = registry.entry("intake.land-set")


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """The FULL profile, which carries ``intake set``."""
    return _machine(tmp_path, monkeypatch, "full")


@pytest.fixture(autouse=True)
def fresh_cache():
    intake_cli.reset_cache()
    yield
    intake_cli.reset_cache()


class SetTail(Tail):
    """``sync land``'s stand in, answering the rehearsal and the backfill too.

    The rehearsal says adds only by default; ``rehearsal`` replaces that
    answer per set job, and ``names`` the name step's per folder.
    """

    def __init__(self) -> None:
        super().__init__()
        #: What ``intake inspiration --rehearse`` answers: adds only unless replaced (U1180).
        self.backfill: tuple[int, dict[str, Any]] = _ok({"totals": {"rehearsal": {
            "verdict": "skipped", "reason": "adds only", "plan_digest": "d-backfill"}}})
        self.landing = self._landing
        self.rehearsal: dict[str, tuple[int, dict[str, Any]]] = {}
        self.names: dict[str, tuple[int, dict[str, Any]]] = {}

    def __call__(self, argv: list[str]) -> tuple[int, dict[str, Any]]:
        if "inspiration" in argv:
            self.calls.append(list(argv))
            if "--rehearse" in argv:
                return self.backfill
            return _refused(_gate("backfill-run", tail_chain.INSPIRATION_GATE), outcome="blocked")
        if "name" in argv and "apply" in argv:
            root = argv[argv.index("--root") + 1]
            if root in self.names:
                self.calls.append(list(argv))
                return self.names[root]
        return super().__call__(argv)

    def _landing(self, argv: list[str]) -> tuple[int, dict[str, Any]]:
        job_id = argv[argv.index("--set") + 1]
        if "--rehearse" in argv:
            if job_id in self.rehearsal:
                return self.rehearsal[job_id]
            return _ok({"digest": f"d-{job_id}", "totals": {"rehearsal": {
                "verdict": "skipped", "reason": "adds only"}}})
        folder = Path(argv[2])
        shown = {
            "lands in": f"/music/INBOX/2026-12-17 Set {job_id}",
            "set playlist": f"Set {job_id}",
            "set tracks": 3,
            "set left out": 1,
            "folder": str(folder),
        }
        return _refused(_gate(f"land-{job_id}", tail_chain.LAND_GATE, shown=shown), outcome="blocked")

    def folders(self, words: tuple[str, ...]) -> list[str]:
        """The folder each call of ``words`` ran over, in order."""
        found = []
        for argv in self.calls:
            if tuple(argv[: len(words)]) == words:
                found.append(next(a for a in argv if "/" in a and not a.endswith(".json")))
        return found


@pytest.fixture
def tail(monkeypatch) -> SetTail:
    stand_in = SetTail()
    monkeypatch.setattr(tail_chain, "dispatch", stand_in)
    return stand_in


def _track(title: str, isrcs: dict[str, str]) -> dict[str, Any]:
    track = {"artist": "Probe", "title": title, "origin": match.TIDAL, "ref": f"tid-{title}"}
    return {**track, **({"isrc": isrcs[title]} if title in isrcs else {})}


def set_job(cfg: config.Config, script, *titles: str, isrcs: dict[str, str] | None = None) -> str:
    """One set job over ``titles``, queued as ``intake set`` queues one and run; each
    title not owned is downloadable, and carries its ISRC in ``isrcs``."""
    tracks = {f"tid-{title}": _track(title, isrcs or {}) for title in titles}
    for title in titles:
        script.landings[f"tid-{title}"] = Landing(kind="lossless")
    with jobs.open_store() as store:
        job = jobs.enqueue(
            store, handler_key=set_playlist.SET_KEY, cfg=cfg, item_ids=tuple(tracks),
            payload={
                intake_cli.TRACKS: tracks, intake_cli.SOURCE: "https://example.invalid/a-set",
                intake_cli.CALLS: len(titles), intake_cli.UNREACHED: 0, intake_cli.PARTS: 1,
                intake_cli.PAGE: {},
            },
        )
    resumed = exited(drive(cli_jobs.argv_for(job)))
    assert resumed["data"]["state"] == str(jobs.JobState.SUCCEEDED), resumed
    return job.job_id


def _folder(cfg: config.Config, job_id: str) -> Path:
    return land_set.folder_of(cfg, job_id)


def _files(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir() if p.is_file()) if folder.is_dir() else []


def _summary(envelope: dict) -> dict:
    cause = envelope.get("cause") or {}
    if "land_set" in (cause.get("detail") or {}):
        return cause["detail"]["land_set"]["summary"]
    return envelope["data"]["summary"]


def _of(envelope: dict, job_id: str) -> dict:
    (found,) = [one for one in _summary(envelope)["jobs"] if one["job"] == job_id]
    return found


def _landed_by_hand(
    monkeypatch, cfg: config.Config, job_id: str, landed: set[str], *titles: str
) -> None:
    """The person answered the set's gate and applied it: its files left its folder into
    the library, which now owns ``titles``, and its playlist is recorded."""
    target = cfg.library.root / "Music" / f"landed {job_id}"
    target.mkdir(parents=True)
    for path in _folder(cfg, job_id).iterdir():
        shutil.move(str(path), target / path.name)
    for title in titles:
        owned(cfg.library.root, f"Probe - {title}.flac")
    landed.add(job_id)
    # The set's landing records, which its recorded name and its list's part read.
    monkeypatch.setattr(
        set_playlist, "_landed",
        lambda _cfg, job: ({"job": job, "name": f"Set {job}"},) if job in landed else (),
    )


def _download_jobs() -> list[jobs.Job]:
    key = registry.entry("acquire.download").handler_key
    with jobs.open_store() as store:
        return [job for job in jobs.list_jobs(store) if job.handler_key == key]


# 1. The declaration


def test_the_verb_queues_nothing_of_its_own_and_declares_no_gate_of_its_own():
    assert not ENTRY.long_running and ENTRY.argv_builder is None and ENTRY.gates == ()
    assert ENTRY.writes == frozenset({"files"}) and ENTRY.destructive
    assert ENTRY.module == "cratekit.cli.land_set"
    assert land_set.STEPS.index(land_set.REHEARSE) < land_set.STEPS.index(land_set.LAND)


def test_each_set_has_a_folder_of_its_own_directly_inside_staging(machine):
    cfg, _script = machine
    root = cfg.paths.download_staging.expanduser().absolute()
    assert land_set.folder_of(cfg, "j-1") == root / "set-j-1"
    assert land_set.folder_of(cfg, "j-1") != land_set.folder_of(cfg, "j-2")


# 2. The brief's scenarios


def test_two_sets_land_as_two_batches_with_no_file_crossing(machine, monkeypatch, tail):
    """The first set waits at its gate and the second is not started, so its plan is read
    after the first landing (R-1870); run again, the second lands alone from its own folder."""
    cfg, script = machine
    first = set_job(cfg, script, "One", "Two")
    second = set_job(cfg, script, "Three")

    envelope = exited(drive(["intake", "land-set", first, second]), ExitCode.PENDING_HUMAN)
    assert _of(envelope, first)["state"] == land_set.WAITING
    assert _of(envelope, second)["state"] == land_set.NOT_STARTED
    assert _files(_folder(cfg, first)) == ["tid-One.wav", "tid-Two.wav"]
    assert not _folder(cfg, second).exists(), "the second set downloaded before the first landed"
    assert len(_download_jobs()) == 1
    said = envelope["pending_human_action"]
    assert f"set job(s) {second} wait" in said["summary"]
    assert any(f"crate intake land-set {first} {second}" in step for step in said["steps"])
    assert any(
        f"crate run decide land-{first} intake.land.native apply --actor session" in step
        for step in said["steps"]
    )
    waiting = _of(envelope, first)
    assert waiting["batch"] == f"2026-12-17 Set {first}"
    assert waiting["playlist"] == f"Set {first}" and waiting["members"] == 3
    assert waiting["left_out_of_playlist"] == 1

    landed: set[str] = set()
    _landed_by_hand(monkeypatch, cfg, first, landed, "One", "Two")
    tail.calls.clear()
    envelope = exited(drive(["intake", "land-set", first, second]), ExitCode.PENDING_HUMAN)
    assert _of(envelope, first)["state"] == land_set.LANDED
    assert _of(envelope, second)["state"] == land_set.WAITING
    assert _files(_folder(cfg, second)) == ["tid-Three.wav"]
    second_folder = str(_folder(cfg, second))
    for words in (("tag", "folder"), ("analyze", "run"), ("intake", "land")):
        assert set(tail.folders(words)) == {second_folder}, words
    (live,) = [argv for argv in tail.calls if argv[:2] == ["intake", "land"] and "--rehearse" not in argv]
    assert live[live.index("--set") + 1] == second


def test_downloads_finished_in_the_other_order_still_cross_no_file(machine, monkeypatch, tail):
    """The second set's download finished first, by hand into its own folder; the first
    set's run lands only its own and leaves the second's files where they are."""
    cfg, script = machine
    first = set_job(cfg, script, "One")
    second = set_job(cfg, script, "Two")
    folder = _folder(cfg, second)
    listed = exited(drive(["intake", "missing", "--job", second, "--staging", str(folder)]))
    queued = exited(drive(
        ["acquire", "download", listed["data"]["summary"]["list"], "--into", str(folder)]
    ))
    exited(drive(["acquire", "download", "--job", queued["data"]["job_id"]]))
    assert _files(folder) == ["tid-Two.wav"]

    envelope = exited(drive(["intake", "land-set", first, second]), ExitCode.PENDING_HUMAN)
    assert _of(envelope, first)["state"] == land_set.WAITING
    assert _files(_folder(cfg, first)) == ["tid-One.wav"]
    assert _files(folder) == ["tid-Two.wav"], "the first set's run touched the second's files"
    assert set(tail.folders(("tag", "folder"))) == {str(_folder(cfg, first))}


def test_a_file_already_in_the_staging_root_is_left_there(machine, monkeypatch, tail):
    cfg, script = machine
    root = cfg.paths.download_staging.expanduser().absolute()
    root.mkdir(parents=True, exist_ok=True)
    stray = root / "Another Download.wav"
    stray.write_bytes(b"RIFF")
    job_id = set_job(cfg, script, "One")

    exited(drive(["intake", "land-set", job_id]), ExitCode.PENDING_HUMAN)
    assert stray.read_bytes() == b"RIFF"
    assert _files(_folder(cfg, job_id)) == ["tid-One.wav"]
    for argv in tail.calls:
        assert str(root) not in argv, f"a step ran over the staging root: {argv}"


def test_a_set_whose_name_apply_refuses_stops_alone(machine, monkeypatch, tail):
    """Two files rendering one name stop that set before its rehearsal, both named; the
    next set goes on to its gate."""
    cfg, script = machine
    first = set_job(cfg, script, "One", "Two")
    second = set_job(cfg, script, "Three")
    held = [
        {"from": "tid-One.wav", "path": "a", "why": "another file renders the same name"},
        {"from": "tid-Two.wav", "path": "b", "why": "another file renders the same name"},
    ]
    tail.names[str(_folder(cfg, first))] = _refused(Cause(
        reason="rename-incomplete",
        message="0 file(s) were renamed, and 2 file(s) this plan named were not",
        remediation=Remediation(steps=("move one copy out of the folder",)),
        retryable=True,
        origin=("test",),
        detail={"renamed": 0, "incomplete_count": 2, "incomplete": held},
    ))

    envelope = exited(drive(["intake", "land-set", first, second]), ExitCode.PENDING_HUMAN)
    stopped = _of(envelope, first)
    assert stopped["state"] == land_set.STOPPED and stopped["stopped_at"] == land_set.NAME
    assert [one["from"] for one in stopped["cause"]["detail"]["incomplete"]] == [
        "tid-One.wav", "tid-Two.wav"
    ]
    assert _files(_folder(cfg, first)) == ["tid-One.wav", "tid-Two.wav"]
    assert str(_folder(cfg, first)) not in tail.folders(("intake", "land"))
    assert _of(envelope, second)["state"] == land_set.WAITING
    assert [w["code"] for w in envelope["warnings"]].count(land_set.STOPPED_WARNING) == 1
    assert _summary(envelope)["stopped"] == [first]


def test_a_set_with_every_track_owned_plans_its_playlist_with_nothing_to_download(
    machine, monkeypatch, tail
):
    cfg, script = machine
    for title in ("One", "Two"):
        owned(cfg.library.root, f"Probe - {title}.flac")
    job_id = set_job(cfg, script, "One", "Two")

    envelope = exited(drive(["intake", "land-set", job_id]), ExitCode.PENDING_HUMAN)
    assert _download_jobs() == []
    assert script.fetched == []
    assert ("tag", "folder") not in tail.verbs()
    backfill = ["intake", "inspiration", "--job", job_id]
    # REHEARSED UNDER THE GATE'S OWN RUN, only when required (U1180): a plan that only
    # adds is skipped, so the gate is not shown again.
    assert [argv for argv in tail.calls if "inspiration" in argv] == [
        backfill, ["--run", "backfill-run", *backfill, "--rehearse", "--if-required"],
    ]
    said = _of(envelope, job_id)["rehearsal"]
    assert (said["verdict"], said["reason"]) == ("skipped", "adds only")
    assert _of(envelope, job_id)["stopped_at"] == tail_chain.INSPIRATION_GATE
    assert any(
        "intake.inspiration.approve apply --actor session" in step
        for step in envelope["pending_human_action"]["steps"]
    )
    assert envelope["pending_human_action"]["verify_verb"] == "intake.inspiration"


def _backfilled(machine, tail) -> tuple[dict, str]:
    """A set the library owns whole, run to its playlist's gate."""
    cfg, script = machine
    owned(cfg.library.root, "Probe - One.flac")
    job_id = set_job(cfg, script, "One")
    return exited(drive(["intake", "land-set", job_id]), ExitCode.PENDING_HUMAN), job_id


def _rows(envelope: dict, step: str) -> list[dict]:
    return [row for row in envelope["data"]["checks"] if row["title"] == step]


def test_a_playlist_that_needed_a_rehearsal_is_rehearsed_and_its_gate_shown_again(machine, tail):
    """U1180: the gate left waiting is the one shown after the rehearsal, reading ``equal``."""
    tail.backfill = _ok({"totals": {"rehearsal": {
        "verdict": "rehearsed", "run": "backfill-run", "plan_digest": "d-backfill"}}})
    note = {"code": "inspiration-rehearsed", "message": "run crate intake inspiration"}
    tail.backfill[1]["warnings"] = [note, {"code": "set-playlist-kept", "message": "kept"}]
    envelope, job_id = _backfilled(machine, tail)
    under = ["--run", "backfill-run", "intake", "inspiration", "--job", job_id]
    assert tail.calls[-2:] == [[*under, "--rehearse", "--if-required"], under]
    assert _of(envelope, job_id)["stopped_at"] == tail_chain.INSPIRATION_GATE
    assert _of(envelope, job_id)["rehearsal"] == {
        "verdict": "rehearsed", "rehearsal_run": "backfill-run", "plan_digest": "d-backfill",
    }
    assert [row["status"] for row in _rows(envelope, land_set.REHEARSE)] == ["ok"]
    # The rehearsal's own note would send a person to a second gate; every other one stays.
    codes = [one["code"] for one in envelope["warnings"]]
    assert note["code"] not in codes and "set-playlist-kept" in codes


def test_a_playlist_whose_rehearsal_failed_waits_with_a_warning_row(machine, tail):
    """The gate waits as it was shown, and the row names the command that rehearses it."""
    tail.backfill = _refused(Cause(
        reason="snapshot-integrity-failed", message="the copy is not sound",
        remediation=Remediation(steps=("look",)), retryable=True, origin=("test",), detail={},
    ))
    envelope, job_id = _backfilled(machine, tail)
    assert "--rehearse" in tail.calls[-1], "the gate was shown again after a failed rehearsal"
    assert _of(envelope, job_id)["state"] == land_set.WAITING
    (row,) = _rows(envelope, land_set.REHEARSE)
    assert row["status"] == "warn"
    assert "snapshot-integrity-failed: the copy is not sound" in row["detail"]
    assert f"crate intake inspiration --job {job_id} --rehearse" in row["detail"]
    assert _of(envelope, job_id)["rehearsal"]["verdict"] == "failed"


def test_a_playlist_stopped_at_the_acknowledgment_is_not_rehearsed(machine, monkeypatch, tail):
    real = SetTail.__call__

    def lapsed(self, argv):
        if "inspiration" in argv:
            self.calls.append(list(argv))
            return _refused(Cause(
                reason=tail_chain.ACK_STOP, message="acknowledge the backup",
                remediation=Remediation(steps=("look",)), retryable=True, origin=("test",), detail={},
            ))
        return real(self, argv)

    monkeypatch.setattr(SetTail, "__call__", lapsed)
    _envelope, job_id = _backfilled(machine, tail)
    assert tail.calls[-1] == ["intake", "inspiration", "--job", job_id]


def test_a_set_whose_rehearsal_refuses_stops_there_and_the_next_still_runs(
    machine, monkeypatch, tail
):
    cfg, script = machine
    first = set_job(cfg, script, "One")
    second = set_job(cfg, script, "Two")
    tail.rehearsal[first] = _refused(Cause(
        reason="rehearsal-verdict-refused",
        message="the rehearsal on a copy read back a row it did not plan",
        remediation=Remediation(remedy=Remedy.REPORT_DEFECT),
        retryable=False,
        origin=("test",),
    ))

    envelope = exited(drive(["intake", "land-set", first, second]), ExitCode.PENDING_HUMAN)
    stopped = _of(envelope, first)
    assert stopped["state"] == land_set.STOPPED and stopped["stopped_at"] == land_set.REHEARSE
    assert stopped["rehearsal"]["verdict"] == tail_chain.REHEARSAL_FAILED
    lands = [argv for argv in tail.calls if argv[:2] == ["intake", "land"] and "--rehearse" not in argv]
    assert [argv[argv.index("--set") + 1] for argv in lands] == [second]
    assert _of(envelope, second)["state"] == land_set.WAITING


def test_a_run_whose_every_set_stops_ends_on_the_first_refusal(machine, monkeypatch, tail):
    cfg, script = machine
    job_id = set_job(cfg, script, "One")
    tail.rehearsal[job_id] = _refused(Cause(
        reason="rehearsal-verdict-refused", message="the rehearsal failed",
        remediation=Remediation(remedy=Remedy.REPORT_DEFECT), retryable=False, origin=("test",),
    ))

    envelope = exited(drive(["intake", "land-set", job_id]), ExitCode.REFUSED_BY_POLICY)
    assert envelope["cause"]["reason"] == "rehearsal-verdict-refused"
    assert _of(envelope, job_id)["state"] == land_set.STOPPED
    assert any(f"crate intake land-set {job_id}" in step
               for step in envelope["cause"]["remediation"]["steps"])


def test_rekordbox_running_refuses_before_any_download(machine, monkeypatch, tail):
    cfg, script = machine
    job_id = set_job(cfg, script, "One")
    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: True)

    envelope = exited(drive(["intake", "land-set", job_id]), ExitCode.REKORDBOX_OPEN)
    assert envelope["cause"]["reason"] == "rekordbox-running"
    assert tail.calls == []
    assert _download_jobs() == [] and script.fetched == []
    assert not _folder(cfg, job_id).exists()


def test_a_track_refused_for_good_is_named_and_the_set_still_lands(machine, monkeypatch, tail):
    cfg, script = machine
    job_id = set_job(cfg, script, "One", "Two")
    script.landings["tid-Two"] = Landing(kind="lossy")

    envelope = exited(drive(["intake", "land-set", job_id]), ExitCode.PENDING_HUMAN)
    waiting = _of(envelope, job_id)
    assert waiting["state"] == land_set.WAITING
    assert [row["item_id"] for row in waiting["download_refused"]] == ["tid-Two"]
    codes = [w["code"] for w in envelope["warnings"]]
    assert land_set.REFUSED_WARNING in codes
    assert "sync-land-leftovers" not in codes, "a set named a pass's leftovers log"
    assert _files(_folder(cfg, job_id)) == ["tid-One.wav"]


def test_a_job_that_is_not_a_finished_set_refuses_before_any_download(machine, monkeypatch, tail):
    cfg, script = machine
    good = set_job(cfg, script, "One")
    with jobs.open_store() as store:
        other = jobs.enqueue(
            store, handler_key="intake.playlist", payload={}, cfg=cfg, item_ids=("x",)
        )

    envelope = exited(drive(["intake", "land-set", good, other.job_id]), ExitCode.PRECONDITION)
    assert other.job_id in envelope["cause"]["message"]
    assert tail.calls == [] and _download_jobs() == []


# 3. The two flags the verb hands its steps


def test_the_missing_list_reads_the_sets_own_folder_and_never_the_root(machine, monkeypatch, tail):
    """A file another download left in the root carrying the set's ISRC is staged to a
    plain listing and not to the set's: the set downloads its own copy, the root's stays."""
    cfg, script = machine
    isrc = "GBAAA2612001"
    job_id = set_job(cfg, script, "One", isrcs={"One": isrc})
    root = cfg.paths.download_staging.expanduser().absolute()
    root.mkdir(parents=True, exist_ok=True)
    other = root / "Another Download.wav"
    other.write_bytes(wav_bytes())
    assert tags.write_tags(other, {"artist": "Probe", "title": "One", "isrc": isrc})

    plain = exited(drive(["intake", "missing", "--job", job_id]))["data"]["summary"]
    assert plain["staged"] == 1 and not plain.get("list")
    folder = _folder(cfg, job_id)
    own = exited(drive(["intake", "missing", "--job", job_id, "--staging", str(folder)]))
    assert own["data"]["summary"]["staged"] == 0 and own["data"]["summary"]["list"]

    exited(drive(["intake", "land-set", job_id]), ExitCode.PENDING_HUMAN)
    assert _files(folder) == ["tid-One.wav"]
    assert other.is_file() and _files(root) == ["Another Download.wav"]


def test_a_download_into_a_folder_outside_staging_is_refused_and_queues_nothing(machine, tmp_path):
    cfg, script = machine
    job_id = set_job(cfg, script, "One")
    folder = _folder(cfg, job_id)
    listed = exited(drive(["intake", "missing", "--job", job_id, "--staging", str(folder)]))
    path = listed["data"]["summary"]["list"]
    root = cfg.paths.download_staging.expanduser().absolute()
    root.mkdir(parents=True, exist_ok=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "set-link").symlink_to(outside, target_is_directory=True)
    for wrong in (
        tmp_path / "elsewhere", root, root / ".hidden", root / "a" / "b", root / "set-link"
    ):
        refused = exited(
            drive(["acquire", "download", path, "--into", str(wrong)]), ExitCode.PRECONDITION
        )
        assert refused["cause"]["reason"] == "intake-list-unusable", wrong
    assert _download_jobs() == []


def test_a_bare_folder_name_lands_inside_staging_and_a_relative_path_or_dot_name_refuses(
    machine, tmp_path, monkeypatch
):
    """U1170: a name with no separator is a folder inside download staging, whatever
    the working directory; a relative path with a separator and a dot name still refuse."""
    cfg, script = machine
    job_id = set_job(cfg, script, "One")
    folder = _folder(cfg, job_id)
    listed = exited(drive(["intake", "missing", "--job", job_id, "--staging", str(folder)]))
    path = listed["data"]["summary"]["list"]
    root = cfg.paths.download_staging.expanduser().absolute()
    root.mkdir(parents=True, exist_ok=True)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    for wrong in ("a/b", f"./{folder.name}", ".", "..", ".hidden", "", " ", "~", f"~{folder.name}"):
        refused = exited(
            drive(["acquire", "download", path, "--into", wrong]), ExitCode.PRECONDITION
        )
        assert refused["cause"]["reason"] == "intake-list-unusable", wrong
    assert _download_jobs() == []
    queued = exited(drive(["acquire", "download", path, "--into", folder.name]))
    with jobs.open_store() as store:
        frozen = jobs.get(store, queued["data"]["job_id"]).payload
    assert Path(frozen[acquire_cli.INTO]) == root / folder.name
    assert not (elsewhere / folder.name).exists()


def test_a_continued_download_refuses_a_folder_since_its_job_froze_one(machine):
    cfg, script = machine
    job_id = set_job(cfg, script, "One")
    folder = _folder(cfg, job_id)
    listed = exited(drive(["intake", "missing", "--job", job_id, "--staging", str(folder)]))
    queued = exited(drive(
        ["acquire", "download", listed["data"]["summary"]["list"], "--into", str(folder)]
    ))
    job = queued["data"]["job_id"]
    refused = exited(
        drive(["acquire", "download", "--job", job, "--into", str(folder)]), ExitCode.PRECONDITION
    )
    assert "froze its own" in refused["cause"]["message"]
    with jobs.open_store() as store:
        assert jobs.get(store, job).state is jobs.JobState.QUEUED


def test_a_second_run_reuses_the_sets_download_and_downloads_nothing_again(
    machine, monkeypatch, tail
):
    """A set waiting at its gate, run again unanswered, is planned again over its own
    folder from the download it already has (the same job, nothing fetched twice)."""
    cfg, script = machine
    job_id = set_job(cfg, script, "One")
    exited(drive(["intake", "land-set", job_id]), ExitCode.PENDING_HUMAN)
    fetched = len(script.fetched)

    envelope = exited(drive(["intake", "land-set", job_id]), ExitCode.PENDING_HUMAN)
    assert len(script.fetched) == fetched and len(_download_jobs()) == 1
    assert _of(envelope, job_id)["state"] == land_set.WAITING
    assert _files(_folder(cfg, job_id)) == ["tid-One.wav"]


# 4. The guards the scenarios above do not reach


def test_a_blank_job_identifier_refuses_before_anything_runs(machine, tail):
    envelope = exited(drive(["intake", "land-set", " "]), ExitCode.PRECONDITION)
    assert envelope["cause"]["reason"] == "intake-list-unusable"
    assert tail.calls == [] and _download_jobs() == []


def test_a_set_job_not_finished_refuses_before_any_download(machine, tail):
    cfg, script = machine
    good = set_job(cfg, script, "One")
    with jobs.open_store() as store:
        open_set = jobs.enqueue(
            store, handler_key=set_playlist.SET_KEY, cfg=cfg, item_ids=("tid-Two",),
            payload={intake_cli.TRACKS: {"tid-Two": _track("Two", {})}},
        )

    envelope = exited(
        drive(["intake", "land-set", good, open_set.job_id]), ExitCode.PRECONDITION
    )
    assert f"job {open_set.job_id} is queued, not succeeded" in envelope["cause"]["message"]
    assert tail.calls == [] and _download_jobs() == []
    assert not _folder(cfg, good).exists()


def test_a_track_refused_for_good_leaves_a_landed_set_landed_on_every_later_run(
    machine, monkeypatch, tail
):
    """Round two's first finding: Two is lossy only, One landed; the runs after read the
    set landed and end clean, asking the provider for Two once for the new part only."""
    cfg, script = machine
    job_id = set_job(cfg, script, "One", "Two")
    script.landings["tid-Two"] = Landing(kind="lossy")
    exited(drive(["intake", "land-set", job_id]), ExitCode.PENDING_HUMAN)
    _landed_by_hand(monkeypatch, cfg, job_id, set(), "One")

    envelope = exited(drive(["intake", "land-set", job_id]))
    assert _of(envelope, job_id)["state"] == land_set.LANDED
    assert envelope["outcome"] == "no_op"
    fetched = len(script.fetched)
    envelope = exited(drive(["intake", "land-set", job_id]))
    assert _of(envelope, job_id)["state"] == land_set.LANDED
    assert len(script.fetched) == fetched, "a later run asked the provider again"


def test_a_set_with_nothing_missing_whose_folder_holds_files_lands_them(
    machine, monkeypatch, tail
):
    """Its download is in its folder and the library now owns the track another way:
    the folder still takes the tail and the landing, not the backfill."""
    cfg, script = machine
    job_id = set_job(cfg, script, "One")
    exited(drive(["intake", "land-set", job_id]), ExitCode.PENDING_HUMAN)
    owned(cfg.library.root, "Probe - One.flac")
    tail.calls.clear()

    envelope = exited(drive(["intake", "land-set", job_id]), ExitCode.PENDING_HUMAN)
    assert _of(envelope, job_id)["stopped_at"] == tail_chain.LAND_GATE
    assert ("intake", "inspiration") not in [tuple(argv[:2]) for argv in tail.calls]
    assert tail.folders(("intake", "land")) == [str(_folder(cfg, job_id))] * 2


def test_a_download_of_the_same_list_into_staging_itself_is_not_the_sets(
    machine, monkeypatch, tail
):
    """The list downloaded by hand into staging, as the sitting did: the set downloads its
    own copy into its folder rather than reading that job's tracks as its own."""
    cfg, script = machine
    job_id = set_job(cfg, script, "One")
    folder = _folder(cfg, job_id)
    listed = exited(drive(["intake", "missing", "--job", job_id, "--staging", str(folder)]))
    queued = exited(drive(["acquire", "download", listed["data"]["summary"]["list"]]))
    exited(drive(["acquire", "download", "--job", queued["data"]["job_id"]]))
    root = cfg.paths.download_staging.expanduser().absolute()
    assert _files(root) == ["tid-One.wav"]

    exited(drive(["intake", "land-set", job_id]), ExitCode.PENDING_HUMAN)
    assert len(_download_jobs()) == 2
    assert _files(folder) == ["tid-One.wav"] and _files(root) == ["tid-One.wav"]


def test_a_set_landed_in_part_whose_answered_question_asks_a_track_again_is_not_landed(
    machine, monkeypatch, tail
):
    """Round one's finding, and round two's second: Two was offered for review, One landed,
    and Two's question was answered rejected since; the next run downloads Two as the
    set's second part and waits at its gate, and a run again reuses that download."""
    cfg, script = machine
    owned(cfg.library.root, "Probe - Two (Some Remix).flac")
    job_id = set_job(cfg, script, "One", "Two")
    first = exited(drive(["intake", "land-set", job_id]), ExitCode.PENDING_HUMAN)
    assert _of(first, job_id)["offered"] == 1
    assert _files(_folder(cfg, job_id)) == ["tid-One.wav"]
    _landed_by_hand(monkeypatch, cfg, job_id, set(), "One")
    with review.open_store(cfg) as store:
        (item,) = review.list_items(store).items
    exited(drive(["review", "resolve", item.item_id, "--verdict", "rejected"]))

    envelope = exited(drive(["intake", "land-set", job_id]), ExitCode.PENDING_HUMAN)
    assert _of(envelope, job_id)["state"] == land_set.WAITING
    assert _files(_folder(cfg, job_id)) == ["tid-Two.wav"]
    assert len(_download_jobs()) == 2
    fetched = len(script.fetched)
    envelope = exited(drive(["intake", "land-set", job_id]), ExitCode.PENDING_HUMAN)
    assert _of(envelope, job_id)["state"] == land_set.WAITING
    assert len(script.fetched) == fetched and len(_download_jobs()) == 2
