"""U1130: the provider client's log records are kept off the terminal, errors kept for a failed run."""

from __future__ import annotations

import logging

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


def test_a_record_past_the_hold_is_counted_not_kept(monkeypatch):
    client_log.quiet()
    monkeypatch.setattr(client_log, "_RECORDS", [])
    monkeypatch.setattr(client_log, "_SEEN", 0)
    monkeypatch.setattr(client_log, "HOLD", 1)
    logging.getLogger("tidalapi").error("first")
    logging.getLogger("tidalapi").error("second")
    assert client_log.kept(0) == (("tidalapi: first",), 1)
