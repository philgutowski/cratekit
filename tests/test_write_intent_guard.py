"""Every handle ``commit_guarded`` commits was opened with write intent (R-2132).

An open with ``require_closed`` left False asks neither the two process refusal
at the open, the application pin, nor U978's probe of a rekordbox update, so a
schema an update migrated reaches the write unjudged; the commit side refuses a
running rekordbox and nothing else. The tree writes of ``route`` and
``rebuild`` were opened that way until R-2132. This guard reads the source,
through ``tests/_write_intent.py``, and runs nothing.
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import pytest

from tests import _write_intent as intent

SRC = Path(__file__).resolve().parent.parent / "src"

#: The ends the trace cannot follow, by where it stopped and the commit it came
#: from, each with why the handle is opened to write at run time. A new entry is
#: a decision, not a diff: make the site followable first.
DECLARED_UNFOLLOWED = {
    (
        "cratekit.favorites.order:apply",
        "cratekit.favorites.order:apply",
    ): "run as engine.apply by favorites.spine's written, which opens through spine.handle(write=True)",
    (
        "cratekit.favorites.split:apply",
        "cratekit.favorites.split:apply",
    ): "run as engine.apply by favorites.spine's written, which opens through spine.handle(write=True)",
    (
        "cratekit.intake.file_cli:_file_native.write",
        "cratekit.intake.native:apply_rows",
    ): "run by land_native.ask_then_write, reached through land_cli's lazy module attribute, "
    "which opens with require_closed=True",
    (
        "cratekit.intake.shelve_cli:intake_shelve.write",
        "cratekit.intake.shelve:apply",
    ): "run by land_native.ask_then_write, reached through land_cli's lazy module attribute, "
    "which opens with require_closed=True",
    (
        "cratekit.sync.twins_cli:_rehearsed_write.write",
        "cratekit.sync.twins:write",
    ): "run as the write of intake.rehearsal_verbs.rehearse, which opens the rehearsal's copy "
    "with require_closed=True (U1093); the live write opens through twins_cli.written",
    (
        "cratekit.cli.verbs.repair_link:_rehearse.write",
        "cratekit.write.row_link:apply_probes",
    ): "run as the write of intake.rehearsal_verbs.rehearse, which opens the rehearsal's copy "
    "with require_closed=True (U1180); the live write opens through repair_link._write",
    (
        "cratekit.cli.verbs.repair_numbers:_rehearse.write",
        "cratekit.write.numbers:apply",
    ): "run as the write of intake.rehearsal_verbs.rehearse, which opens the rehearsal's copy "
    "with require_closed=True (U1180); the live write opens through repair_numbers._write",
    (
        "cratekit.cli.verbs.repair_rows:_rehearse.write",
        "cratekit.write.row_defaults:apply_rows",
    ): "run as the write of intake.rehearsal_verbs.rehearse, which opens the rehearsal's copy "
    "with require_closed=True (U1180); the live write opens through repair_rows._write",
    (
        "cratekit.intake.inspiration_cli:_rehearse.write",
        "cratekit.intake.set_playlist:apply_alone",
    ): "run as the write of intake.rehearsal_verbs.rehearse, which opens the rehearsal's copy "
    "with require_closed=True (U1180); the live write opens through inspiration_cli.written",
    (
        "cratekit.intake.refill_cli:_rehearse.write",
        "cratekit.intake.refill:apply_refill",
    ): "run as the write of intake.rehearsal_verbs.rehearse, which opens the rehearsal's copy "
    "with require_closed=True (U1180); the live write opens through refill_cli.written",
    (
        "cratekit.vocals.mytags:_rehearse.write",
        "cratekit.write.metadata_cli:commit_vocal_tags",
    ): "run as the write of intake.rehearsal_verbs.rehearse, which opens the rehearsal's copy "
    "with require_closed=True (U1180); the live write opens through mytags_vocals itself",
    (
        "cratekit.intake.redate_cli:_rehearsed_write.write",
        "cratekit.intake.redate:write",
    ): "run as the write of intake.rehearsal_verbs.rehearse, which opens the rehearsal's copy "
    "with require_closed=True (U1097); the live write opens through redate_cli.written",
    (
        "cratekit.intake.rotate_cli:_rehearsed_write.write",
        "cratekit.intake.rotate:apply_rotation",
    ): "run as the write of intake.rehearsal_verbs.rehearse, which opens the rehearsal's copy "
    "with require_closed=True (U1119); the live write opens through rotate_cli.written",
    (
        "cratekit.tagging.peak_cli:_rehearsed_write.write",
        "cratekit.organize.mirror_edits:write",
    ): "run as the write of intake.rehearsal_verbs.rehearse, which opens the rehearsal's copy "
    "with require_closed=True (U1125); the live write opens through peak_cli.apply_plan",
    (
        "cratekit.intake.playlist_add_cli:_rehearsed_write.write",
        "cratekit.write.playlist_add:apply",
    ): "run as the write of intake.rehearsal_verbs.rehearse, which opens the rehearsal's copy "
    "with require_closed=True (U1142); the live write opens through playlist_add_cli.written",
    (
        "cratekit.intake.playlist_add_cli:playlist_add_verb.written",
        "cratekit.write.playlist_add:apply",
    ): "opens through favorites.spine's handle(write=True), read at call time through "
    "playlist_add_cli._spine, which the trace cannot follow (U1142)",
    (
        "cratekit.favorites.add_cli:_rehearsed_write.write",
        "cratekit.favorites.backfill:apply",
    ): "run as the write of intake.rehearsal_verbs.rehearse, which opens the rehearsal's copy "
    "with require_closed=True (U1094); the live write opens through favorites.spine's written "
    "and genre_favorites.refresh_additive",
    (
        "cratekit.favorites.add_cli:_rehearsed_write.write",
        "cratekit.write.genre_favorites:_add_favorites",
    ): "run as the write of intake.rehearsal_verbs.rehearse, which opens the rehearsal's copy "
    "with require_closed=True (U1094); the live write opens through favorites.spine's written "
    "and genre_favorites.refresh_additive",
    (
        "cratekit.favorites.add_cli:_rehearsed_write.write",
        "cratekit.write.genre_favorites:_remove_favorites",
    ): "run as the write of intake.rehearsal_verbs.rehearse, which opens the rehearsal's copy "
    "with require_closed=True (U1094); the live write opens through favorites.spine's written "
    "and genre_favorites.refresh_additive",
    (
        "cratekit.favorites.refresh_cli:favorites_refresh",
        "cratekit.write.genre_favorites:_add_favorites",
    ): "run as the write of intake.rehearsal_verbs.rehearse, which opens the rehearsal's copy "
    "with require_closed=True (U1193); the live write opens through refresh_cli.written",
    (
        "cratekit.favorites.refresh_cli:favorites_refresh",
        "cratekit.write.genre_favorites:_remove_favorites",
    ): "run as the write of intake.rehearsal_verbs.rehearse, which opens the rehearsal's copy "
    "with require_closed=True (U1193); the live write opens through refresh_cli.written",
}

#: The opens R-2132 found, which the trace must reach and find asking to write.
TREE_WRITES = {
    "cratekit.write.routing_cli:apply_inbox",
    "cratekit.write.routing_cli:apply_pending",
    "cratekit.write.rebuild:_opened",
}


@pytest.fixture(scope="module")
def traced() -> intent.Trace:
    return intent.trace(SRC)


def _listed(opens: list[intent.Open]) -> str:
    return "\n".join(f"{o.where} line {o.line}, committed at {o.commit}" for o in opens)


def test_every_commit_in_src_opens_its_handle_with_write_intent(traced):
    missing = traced.without_intent()
    assert missing == [], (
        "these opens reach commit_guarded with require_closed left False, so neither "
        "the application pin nor the probe of a rekordbox update judges the write; "
        "open them with require_closed=True:\n" + _listed(missing)
    )


def test_the_trace_reaches_the_tree_writes_and_finds_them_writing(traced):
    reached = {o.where for o in traced.opens if o.write_intent}
    assert TREE_WRITES <= reached, sorted(TREE_WRITES - reached)


def test_the_ends_the_trace_cannot_follow_are_exactly_the_declared_ones(traced):
    found = {(end.where, end.commit) for end in traced.unfollowed}
    assert found == set(DECLARED_UNFOLLOWED), (
        f"new: {sorted(found - set(DECLARED_UNFOLLOWED))}; "
        f"gone: {sorted(set(DECLARED_UNFOLLOWED) - found)}"
    )


def test_every_commit_in_src_is_traced(traced):
    """A commit the walk skipped would pass unjudged; each reaches an open or a declared end."""
    calls = intent.Source(SRC).calls[intent.COMMIT]
    assert len(calls) >= 25
    judged = {o.commit for o in traced.opens} | {end.commit for end in traced.unfollowed}
    source = intent.Source(SRC)
    assert {source.where(call) for call in source.calls[intent.COMMIT]} <= judged


# ── planted callers, in a source tree of their own ───────────────────────────

WRITER = '''
def open_db(path=None, *, require_closed=False, cfg=None):
    return object()


def commit_guarded(db, *, removals=()):
    pass


def close_db(db):
    pass
'''


def _planted(tmp_path: Path, body: str) -> intent.Trace:
    """Trace a tree holding a stand in writer and one planted module, ``cratekit.planted``."""
    root = tmp_path / "src"
    (root / "cratekit" / "core").mkdir(parents=True)
    (root / "cratekit" / "__init__.py").write_text("")
    (root / "cratekit" / "core" / "__init__.py").write_text("")
    (root / "cratekit" / "core" / "rb_writer.py").write_text(WRITER)
    (root / "cratekit" / "planted.py").write_text(
        "from dataclasses import dataclass\n\nfrom cratekit.core import rb_writer\n"
        + textwrap.dedent(body)
    )
    return intent.trace(root)


def _blamed(trace: intent.Trace) -> list[str]:
    return [o.where for o in trace.without_intent()]


def test_a_planted_caller_that_opens_without_write_intent_is_refused(tmp_path):
    trace = _planted(
        tmp_path,
        """
        def write(cfg):
            db = rb_writer.open_db(cfg=cfg)
            rb_writer.commit_guarded(db)
        """,
    )
    assert _blamed(trace) == ["cratekit.planted:write"]


def test_a_planted_caller_that_opens_to_write_passes(tmp_path):
    trace = _planted(
        tmp_path,
        """
        def write(cfg):
            db = rb_writer.open_db(cfg=cfg, require_closed=True)
            rb_writer.commit_guarded(db)
        """,
    )
    assert _blamed(trace) == [] and trace.unfollowed == []
    assert [o.where for o in trace.opens] == ["cratekit.planted:write"]


def test_an_open_passed_down_to_the_writer_is_followed(tmp_path):
    trace = _planted(
        tmp_path,
        """
        def _commit(cfg, db):
            rb_writer.commit_guarded(db)


        def route(cfg):
            handle = rb_writer.open_db(cfg=cfg)
            try:
                _commit(cfg, handle)
            finally:
                rb_writer.close_db(handle)
        """,
    )
    assert _blamed(trace) == ["cratekit.planted:route"]


def test_an_open_yielded_in_a_tuple_and_unpacked_is_followed(tmp_path):
    trace = _planted(
        tmp_path,
        """
        from contextlib import contextmanager


        @contextmanager
        def _opened(cfg):
            handle = rb_writer.open_db(cfg=cfg)
            yield cfg, handle


        def rebuild(cfg):
            with _opened(cfg) as (entries, handle):
                rb_writer.commit_guarded(handle)
        """,
    )
    assert _blamed(trace) == ["cratekit.planted:_opened"]


def test_an_intent_the_caller_sets_is_judged_by_the_caller(tmp_path):
    body = """
        def _opened(cfg, *, write=False):
            return rb_writer.open_db(cfg=cfg, require_closed=write)


        def rebuild(cfg):
            rb_writer.commit_guarded(_opened(cfg, write={value}))
        """
    assert _blamed(_planted(tmp_path / "a", body.format(value="False"))) == [
        "cratekit.planted:_opened"
    ]
    assert _blamed(_planted(tmp_path / "b", body.format(value="True"))) == []


def test_a_branch_on_the_callers_flag_is_followed_the_way_it_was_set(tmp_path):
    body = """
        def handle(cfg, *, write=False):
            if write:
                db = rb_writer.open_db(cfg=cfg, require_closed=True)
            else:
                db = rb_writer.open_db(cfg=cfg)
            return db


        def written(cfg):
            rb_writer.commit_guarded(handle(cfg, write={value}))
        """
    assert _blamed(_planted(tmp_path / "a", body.format(value="True"))) == []
    assert _blamed(_planted(tmp_path / "b", body.format(value="False"))) == [
        "cratekit.planted:handle"
    ]


def test_a_callback_run_on_a_read_handle_is_followed(tmp_path):
    trace = _planted(
        tmp_path,
        """
        def reading(cfg, apply):
            db = rb_writer.open_db(cfg=cfg)
            return apply(db)


        def planned(cfg):
            return reading(cfg, lambda db: rb_writer.commit_guarded(db))
        """,
    )
    assert _blamed(trace) == ["cratekit.planted:reading"]


def test_a_handle_carried_on_an_object_is_followed_to_its_open(tmp_path):
    trace = _planted(
        tmp_path,
        """
        @dataclass
        class _Run:
            cfg: object
            db: object

            def write(self):
                rb_writer.commit_guarded(self.db)


        def check(cfg):
            run = _Run(cfg, rb_writer.open_db(cfg=cfg))
            return run.compare()


        def resort(cfg):
            run = _Run(cfg, rb_writer.open_db(cfg=cfg))
            _land(run)


        def _land(run):
            run.write()
        """,
    )
    assert _blamed(trace) == ["cratekit.planted:resort"], (
        "the check that never asks the object to write is not blamed for the write"
    )


def test_an_intent_decided_at_run_time_is_unfollowed_never_passed(tmp_path):
    trace = _planted(
        tmp_path,
        """
        def write(cfg, args):
            db = rb_writer.open_db(cfg=cfg, require_closed=bool(args.apply))
            rb_writer.commit_guarded(db)
        """,
    )
    assert trace.opens == []
    assert [(end.where, end.commit) for end in trace.unfollowed] == [
        ("cratekit.planted:write", "cratekit.planted:write")
    ]


def test_a_named_function_passed_as_a_callback_is_followed(tmp_path):
    trace = _planted(
        tmp_path,
        """
        def _write(db):
            rb_writer.commit_guarded(db)


        def reading(cfg, apply):
            db = rb_writer.open_db(cfg=cfg)
            return apply(db)


        def planned(cfg):
            return reading(cfg, _write)
        """,
    )
    assert _blamed(trace) == ["cratekit.planted:reading"]


def test_a_writer_re_exported_through_another_module_is_followed(tmp_path):
    """The caller names the writer where a second module re exports it, as land_cli does."""
    root = tmp_path / "src" / "cratekit"
    _planted(tmp_path, "")
    (root / "helpers.py").write_text(
        "from cratekit.core import rb_writer\n\n\ndef write(db):\n    rb_writer.commit_guarded(db)\n"
    )
    (root / "shim.py").write_text("from cratekit.helpers import write\n")
    (root / "planted.py").write_text(
        "from cratekit.core import rb_writer\nfrom cratekit.shim import write\n\n\n"
        "def route(cfg):\n    write(rb_writer.open_db(cfg=cfg))\n"
    )
    trace = intent.trace(root.parent)
    assert _blamed(trace) == ["cratekit.planted:route"] and trace.unfollowed == []
