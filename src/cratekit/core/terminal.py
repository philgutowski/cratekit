"""Whether a person could answer this invocation, by its controlling terminal.

Foundation, so the gates (through ``session_ack``) and the keychain's
unattended read (U1013) ask one test. A job is spawned in a new session and
the night by launchd, so neither has a controlling terminal.
"""

from __future__ import annotations

import os
import sys


def has_controlling_terminal() -> bool:
    """Whether this invocation has a terminal a person could be sitting at.

    A terminal check, not a read, since no verb reads standard input (R33).
    Falls back to the output stream where there is no terminal device.
    """
    ctermid = getattr(os, "ctermid", None)
    if ctermid is not None:
        try:
            descriptor = os.open(ctermid(), os.O_RDONLY)
        except OSError:
            return False
        os.close(descriptor)
        return True
    stream = sys.__stdout__
    try:
        return bool(stream is not None and stream.isatty())
    except (OSError, ValueError):  # pragma: no cover - a closed stream
        return False


__all__ = ["has_controlling_terminal"]
