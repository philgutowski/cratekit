"""What a rehearsal that watches the music folders says of a verb run beside it (R-3000, R-3013).

A verb's own suite takes :func:`watched` before it drives the verb and gives
:func:`assert_said_to_have_moved` a file the verb wrote, took away or brought.
"""

from __future__ import annotations

from pathlib import Path

from cratekit.core import config
from cratekit.core.cause import Cause, CratekitError
from cratekit.core.exit_codes import ExitCode, Remedy
from cratekit.intake import rehearsal, rehearsal_ask


def watched(cfg: config.Config, *folders: Path) -> rehearsal.Witness:
    """The live library as a rehearsal beginning now lists it, and ``folders`` with it."""
    return rehearsal.witness(cfg, dict.fromkeys((*rehearsal_ask.music_folders(cfg), *folders)))


def judged(before: rehearsal.Witness) -> Cause | None:
    """What the check says of the live library now: its cause, or None where it passes."""
    try:
        rehearsal.assert_untouched(before)
    except CratekitError as refused:
        return refused.cause
    return None


def assert_said_to_have_moved(before: rehearsal.Witness, file: Path, listed: Path | None = None) -> None:
    """The folder of ``file`` moved, no rehearsal's write; with a file of its own added, the defect.

    ``listed`` is the watched folder that says so, for a file in a folder made since.
    """
    listed = listed or file.parent
    cause = judged(before)
    assert cause is not None and cause.reason == "rehearsal-library-moved", cause and cause.message
    assert cause.code is ExitCode.EXTERNAL_WRITER and cause.remediation.remedy is Remedy.PLAN_AGAIN
    assert f"the live folder {listed}" in cause.detail["changed"]
    assert "a rehearsal changed" not in cause.message and "plan again" in cause.message
    (file.parent / "of the rehearsals own.flac").write_bytes(b"audio")
    cause = judged(before)
    assert cause is not None and cause.reason == "internal-error", cause and cause.message
    assert "a rehearsal changed the live folder" in cause.message and str(listed) in cause.message
