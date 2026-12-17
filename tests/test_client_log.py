"""U1130: the provider client's log records are kept off the terminal, errors kept for a failed run."""

from __future__ import annotations

import logging
from collections import deque

from cratekit.core import client_log


def test_quiet_installs_one_handler_and_stops_propagation_however_often_called():
    client_log.quiet()
    client_log.quiet()
    logger = logging.getLogger(client_log.LOGGER)
    assert logger.propagate is False
    keepers = [h for h in logger.handlers if type(h).__name__ == "_Keeper"]
    assert len(keepers) == 1
    assert keepers[0].level == logging.ERROR


def test_only_error_records_are_kept_each_text_once_and_the_rest_counted(monkeypatch):
    client_log.quiet()
    monkeypatch.setattr(client_log, "KEEP", 2)
    before = client_log.mark()
    log = logging.getLogger("tidalapi.session")
    log.warning("No matching tracks found for ISRC '%s'", "QZAAA2600001")
    log.error("Invalid ISRC code '%s'", "QZAAA2600001")
    log.error("Invalid ISRC code '%s'", "QZAAA2600001")
    log.critical("API Response: '%s'", "Must be a valid 12-character ISRC")
    log.error("a third distinct record")
    texts, beyond = client_log.kept(before)
    assert texts == (
        "tidalapi.session: Invalid ISRC code 'QZAAA2600001'",
        "tidalapi.session: API Response: 'Must be a valid 12-character ISRC'",
    )
    assert beyond == 1
    assert client_log.mark() == before + 4
    assert client_log.kept(client_log.mark()) == ((), 0)


def test_a_record_past_the_hold_drops_the_oldest_and_a_late_mark_still_reads(monkeypatch):
    """The review's driven case: past the hold, a record met after a mark is still named."""
    client_log.quiet()
    monkeypatch.setattr(client_log, "_RECORDS", deque(maxlen=2))
    monkeypatch.setattr(client_log, "_SEEN", 0)
    for text in ("first", "second", "third"):
        logging.getLogger("tidalapi").error(text)
    assert client_log.kept(0) == (("tidalapi: second", "tidalapi: third"), 1)
    late = client_log.mark()
    logging.getLogger("tidalapi").error("Login failed")
    assert client_log.kept(late) == (("tidalapi: Login failed",), 0)
