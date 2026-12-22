"""Tagging's row scenarios: a row's genre written from its file (U298).

One guarded session, one row per outcome; its gate, capture and commit are three
of the things U298 gave one home each. Its own file because both suites name ``machine``.
"""

from __future__ import annotations

from cratekit.core.exit_codes import ExitCode
from tests.test_tag_rows import (
    COARSE,
    DEEP,
    GATE,
    MELODIC,
    OLD,
    PROGRESSIVE,
    VERB,
    Track,
    _genre_of,
    build,
)
from tests.test_tag_rows import _field_policies as _field_policies  # noqa: PLC0414
from tests.test_tag_rows import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_tag_rows import _reader_cache as _reader_cache  # noqa: PLC0414
from tests.test_tag_rows import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_tag_rows import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_tag_rows import machine as machine  # noqa: PLC0414
from tests.test_tag_rows import silence as silence  # noqa: PLC0414

OK = int(ExitCode.OK)


def test_row_genres_written_from_their_files(stage, acknowledged, silence):
    cfg = acknowledged
    build(
        cfg,
        silence,
        Track("30", OLD, MELODIC),
        Track("31", OLD, MELODIC),
        Track("32", "", PROGRESSIVE),
        Track("33", DEEP, COARSE),
        Track("34", DEEP, DEEP),
    )

    assert stage.crate(*VERB).code == int(ExitCode.DECISION_REQUIRED)
    refused = stage.json(*VERB)
    assert refused.code == int(ExitCode.DECISION_REQUIRED), refused.stdout
    run_id = refused.envelope["run_id"]
    # REHEARSED FIRST (U1179): the rows on a copy, nothing real written.
    assert stage.json("--run", run_id, *VERB, "--rehearse").code == OK
    assert _genre_of(cfg, "30") == OLD
    assert stage.decide(run_id, GATE, "apply").code == OK

    written = stage.json("--run", run_id, *VERB)
    assert written.code == OK, written.stdout
    assert (_genre_of(cfg, "30"), _genre_of(cfg, "32")) == (MELODIC, PROGRESSIVE)
    # Run again: every row carries its file's word, and the verb says so.
    stage.crate(*VERB)
