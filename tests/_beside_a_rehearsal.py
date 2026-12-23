"""What a rehearsal that watches the music folders says of a verb run beside it (R-3000).

A verb's own suite takes :func:`watched` before it drives the verb and gives
:func:`assert_said_to_have_moved` a file the verb wrote or took away.
"""

from __future__ import annotations

from pathlib import Path

from cratekit.core import config
from cratekit.core.cause import Cause, CratekitError
from cratekit.core.exit_codes import ExitCode, Remedy
from cratekit.intake import rehearsal, rehearsal_ask


def watched(cfg: config.Config) -> rehearsal.Witness:
    """The live library as a rehearsal beginning now lists it."""
    return rehearsal.witness(cfg, rehearsal_ask.music_folders(cfg))


def judged(before: rehearsal.Witness) -> Cause | None:
    """What the check says of the live library now: its cause, or None where it passes."""
    try:
        rehearsal.assert_untouched(before)
    except CratekitError as refused:
        return refused.cause
    return None


def assert_said_to_have_moved(before: rehearsal.Witness, file: Path) -> None:
    """The folder of ``file`` moved, no rehearsal's write; with a file of its own added, the defect."""
    cause = judged(before)
    assert cause is not None and cause.reason == "rehearsal-library-moved", cause and cause.message
    assert cause.code is ExitCode.EXTERNAL_WRITER and cause.remediation.remedy is Remedy.PLAN_AGAIN
    assert f"the live folder {file.parent}" in cause.detail["changed"]
    assert "a rehearsal changed" not in cause.message and "plan again" in cause.message
    (file.parent / "of the rehearsals own.flac").write_bytes(b"audio")
    cause = judged(before)
    assert cause is not None and cause.reason == "internal-error", cause and cause.message
    assert "a rehearsal changed the live folder" in cause.message and str(file.parent) in cause.message
