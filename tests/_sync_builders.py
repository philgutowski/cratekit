"""Helpers shared by the sync, session and routing tests of one slice (U312).

pytest does not rewrite this module's asserts, so each message carries the code.
"""

from __future__ import annotations

import functools
import tempfile
from pathlib import Path

from cratekit.core.exit_codes import ExitCode
from tests._containers import synth_container


def exited(result: tuple[int, dict], expected: ExitCode = ExitCode.OK) -> dict:
    """The envelope of a drive that exited ``expected``, OK unless told otherwise."""
    code, envelope = result
    assert code == int(expected), f"exited {code}, expected {int(expected)}: {envelope!r}"
    return envelope


def failed(result: tuple[int, dict]) -> dict:
    """The envelope of a drive that did not exit OK."""
    code, envelope = result
    assert code != int(ExitCode.OK), f"exited OK: {envelope!r}"
    return envelope


@functools.cache
def silent_flac() -> bytes:
    """One second of silence from the one synthesizer, made once per process and copied."""
    with tempfile.TemporaryDirectory() as folder:
        return synth_container(Path(folder), ".flac").read_bytes()


#: ``pair_model.REKORDBOX_GATE``, spelled here so this module loads no verb.
PAIR_REKORDBOX_GATE = "sync.pair.rekordbox"


def rehearse_pair_run(run_id: str) -> tuple[int, dict]:
    """``sync pair --rehearse --if-required`` under ``run_id``, on the plan its gate showed (U1095).

    The run's own command line, so the held plan is the one read; what a
    sitting and the pass run before the rekordbox gate is answered.
    """
    from cratekit.cli import gates
    from tests.cli_drive import drive

    argv = gates.load(run_id).argv or ("sync", "pair")
    return drive(["--run", run_id, *argv, "--rehearse", "--if-required"])


def pair_decide(argv: list[str]) -> tuple[int, dict]:
    """``run decide`` with ``argv``, a pair run's rekordbox half rehearsed first (U1095).

    Before ``apply`` on ``sync.pair.rekordbox`` the run is rehearsed as a
    sitting rehearses it; a rehearsal that fails is left for the apply to
    refuse, so a test of a stale plan still reads its own refusal.
    """
    from tests.cli_drive import drive

    run_id, gate, answer = argv[0], argv[1], argv[2]
    if gate == PAIR_REKORDBOX_GATE and answer == "apply":
        rehearse_pair_run(run_id)
    return drive(["run", "decide", *argv])
