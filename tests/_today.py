"""The day a test's hand mark is stamped with, read once (U1175).

A module that held ``TODAY = hand_marks.stamp(date.today())`` read the day at
import, while the write it checks read it again later, so a run crossing
midnight UTC compared two days (the nightly macOS run of 2026-12-11). Here the
day is read once, at the test's setup, and pinned where the write reads it, so
the test and the write read one day whatever the clock does in between.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from datetime import date, datetime

#: The modules whose ``date.today()`` a hand mark's stamp reads: the swipe
#: energy answer, the peak tagging, the band tagging, and the mirror's edits that pass the day on.
DAY_READERS = (
    "cratekit.swipe.energies",
    "cratekit.tagging.peak",
    "cratekit.organize.mirror_edits",
    "cratekit.organize.band_set",
)


def pin(monkeypatch, clock: Callable[[], datetime] = datetime.now) -> date:
    """Read the day once off ``clock`` and pin it in every module of :data:`DAY_READERS`."""
    day = clock().date()

    class _Pinned(date):
        @classmethod
        def today(cls) -> date:
            return day

    for name in DAY_READERS:
        module = importlib.import_module(name)
        read = getattr(module, "date", None)
        # Pinned again over an earlier pin, as a test that sets its own clock does.
        assert isinstance(read, type) and issubclass(read, date), f"{name} reads no date.today()"
        monkeypatch.setattr(module, "date", _Pinned)
    return day
