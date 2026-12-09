"""The menu bar app's words for a sync pass, held to the engine's own (U1082).

The app says each of ``crate sync land``'s steps in a plain word and each
refusal a person settles at the Mac in a plain sentence, keyed on the step's
name and the cause's reason. Both live in Swift, which no container compiles,
so this reads ``SyncSaid.swift`` and holds its keys to the names and reasons
the engine raises: a step or reason renamed here fails the battery until the
app's words follow it.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from cratekit.cli import sync_land
from cratekit.core import cause, config, rb_writer, staging_lock
from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import auto_apply

SWIFT = Path(__file__).resolve().parents[1] / "app" / "Sources" / "CrateEngine" / "SyncSaid.swift"


def _keys(table: str) -> set[str]:
    """The string keys of the Swift dictionary literal named ``table``."""
    source = SWIFT.read_text(encoding="utf-8")
    body = re.search(rf"static let {table}: \[String: [A-Za-z]+\] = \[(.*?)\n    \]", source, re.DOTALL)
    assert body, f"SyncSaid.swift declares no {table} table"
    return set(re.findall(r'^\s*"([a-z-]+)":', body.group(1), flags=re.MULTILINE))


def test_every_step_of_sync_land_has_the_apps_word_and_no_other():
    assert len(sync_land.STEPS) == 12
    # U1089. The app's Sync gives --pairs, so its pass counts the pair step too.
    assert sync_land.PAIRED_STEPS == (*sync_land.STEPS, sync_land.PAIR)
    assert _keys("steps") == set(sync_land.PAIRED_STEPS)


def test_rekordbox_running_is_the_reason_the_pass_refuses_with(monkeypatch):
    monkeypatch.setattr(rb_writer, "rekordbox_processes_running", lambda: "rekordbox")
    with pytest.raises(rb_writer.RekordboxRunning) as raised:
        rb_writer.assert_rekordbox_closed("crate sync land")
    assert raised.value.cause.reason in _keys("refusals")


def test_every_refusal_the_app_words_is_one_the_engine_raises_at_the_mac():
    engine = {
        "rekordbox-running",
        staging_lock.HELD,
        config.VOLUME_NOT_MOUNTED,
        "library-volume-unmounted",
        "library-volume-mismatch",
        "backup-acknowledgment-backup-too-old",
    }
    assert _keys("refusals") == engine
    for reason in engine:
        assert reason in cause.REASONS, reason
    # The drive away is the library being unavailable, the backup too old the
    # apply's own wait for a fresh backup: the same causes the phone names.
    for reason in ("library-volume-unmounted", "library-volume-mismatch", config.VOLUME_NOT_MOUNTED):
        assert cause.REASONS[reason] == ExitCode.LIBRARY_UNAVAILABLE
    assert auto_apply._BY_REASON["backup-acknowledgment-backup-too-old"] == auto_apply.BACKUP
