"""R-3000: every module that writes a music file's tags or art or trashes one is named here,
as one that notes the file for a rehearsal beside it or one that does not, and why.

A new writer fails this until it is listed. One that keeps a session record of its write notes
through ``cratekit.intake.file_steps``; one listed as left keeps the refusal it always had, the
rehearsal's own write, and nothing is lost by it. A rename or a file landed is not read here:
no verb notes one.
"""

from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src" / "cratekit"

#: The calls that rewrite one music file's tags or art, or take the file away.
WRITES = frozenset({
    "write_tags", "clear_tags", "strip_tags", "write_tag_values", "write_genre",
    "write_front_cover", "move_to_trash",
})

#: Each writer whose every write is noted, and its own functions that write, where the note is
#: taken around the first of them rather than around the write itself.
NOTED = {
    # tag set, and the swipe pass's genres.
    "tagging/genre_set.py": (),
    # tag rows, a hand row's word copied to its file.
    "tagging/rows.py": (),
    # tag suggest.
    "tagging/suggest.py": (),
    # mirror-edits, tag peak and the swipe pass's bands.
    "organize/mirror_edits.py": ("_write_tags", "_write_peak"),
    "analysis/head_adopt.py": (),
}

NO_RECORD = "keeps no session record of its file write"
STAGING = "tags files in staging, and keeps no session record; a landing's rehearsal watches there"

#: Each writer whose write a rehearsal beside it still calls its own.
LEFT = {
    "acquire/bandcamp_cli.py": STAGING,
    "acquire/fallback_cli.py": STAGING,
    "adopt/revert.py": NO_RECORD,
    "analysis/cli.py": NO_RECORD,
    "cli/verbs/taxonomy_word.py": NO_RECORD,
    "core/restore_tags.py": "a restore, which core runs and a feature package may not reach",
    "core/tags.py": "the engine every writer calls",
    "deletion/run.py": "finish_removed notes for its callers; delete review keeps no session record",
    "tagging/guess.py": NO_RECORD,
    "tagging/remap.py": NO_RECORD,
    "tagging/retag.py": NO_RECORD,
    "tagging/second.py": NO_RECORD,
    "tagging/tag.py": NO_RECORD,
    "vocals/cli.py": NO_RECORD,
    "write/naming_cli.py": NO_RECORD,
}


def _called(node: ast.AST) -> str:
    """The name one call is made by, or empty."""
    if not isinstance(node, ast.Call):
        return ""
    return getattr(node.func, "attr", None) or getattr(node.func, "id", None) or ""


def _writers() -> set[str]:
    return {
        named for path in SRC.rglob("*.py")
        if not (named := path.relative_to(SRC).as_posix()).startswith("_vendor/")
        and any(_called(node) in WRITES for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))))
    }


def _unnoted(tree: ast.AST, through: tuple[str, ...] = ()) -> list[int]:
    """The line of each write, and each call to a function ``through``, that neither a ``with``
    taking a note nor one of those functions holds."""
    held = {
        id(inner)
        for node in ast.walk(tree)
        if (isinstance(node, ast.With)
            and any(_called(one.context_expr) in ("noting", "noted") for one in node.items))
        or (isinstance(node, ast.FunctionDef) and node.name in through)
        for inner in ast.walk(node)
    }
    return [node.lineno for node in ast.walk(tree) if _called(node) in WRITES.union(through) and id(node) not in held]


def test_every_writer_of_a_music_file_is_named_as_noting_it_or_as_left():
    assert _writers() == {*NOTED, *LEFT}
    assert not NOTED.keys() & LEFT.keys()


def test_each_writer_named_as_noting_takes_every_write_inside_a_note():
    for named, through in NOTED.items():
        tree = ast.parse((SRC / named).read_text(encoding="utf-8"))
        assert _unnoted(tree, through) == [], named


def test_a_write_outside_a_note_is_found():
    source = "with noting(p):\n    tags.write_tags(p, {})\nwith other(p):\n    tags.write_tags(p, {})\n"
    assert _unnoted(ast.parse(source)) == [4]
    source = "def mine(p):\n    tags.write_tags(p, {})\nmine(p)\ntags.write_tags(p, {})\nwith noted(p):\n    mine(p)\n"
    assert _unnoted(ast.parse(source), ("mine",)) == [3, 4]


def test_the_notes_key_is_spelled_once_and_written_by_the_one_module_that_asks_who_is_running():
    """A record carrying a step is believed whatever verb wrote it, so nothing else may write one."""
    holders = {
        path.relative_to(SRC).as_posix() for path in SRC.rglob("*.py")
        if "swipe_files" in path.read_text(encoding="utf-8")
        or "file_steps.KEY" in path.read_text(encoding="utf-8")
    }
    assert holders == {"intake/file_steps.py"}
