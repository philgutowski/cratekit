"""R-3000, R-3013: every module that writes a music file's tags or art, trashes one or renames
one is named here, as one that notes the file for a rehearsal beside it or one that does not, and why.

A new writer fails this until it is listed. Each notes through ``cratekit.intake.file_steps``, in the
session record its write keeps or in the journal where it keeps none; one listed as left keeps the
refusal it always had, the rehearsal's own write, and nothing is lost by it. A file copied or
encoded into place is not read here.
"""

from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src" / "cratekit"

#: The calls that rewrite one music file's tags or art, or take the file away.
WRITES = frozenset({
    "write_tags", "clear_tags", "strip_tags", "write_tag_values", "write_genre",
    "write_front_cover", "repair_in_place", "move_to_trash",
})

#: What takes a file's note: the write is inside it, or it is no note.
NOTES = ("noting", "noted", "brought")

#: Each writer whose every write is noted, and its own functions that write, where the note is
#: taken around the first of them rather than around the write itself.
NOTED = {
    # tag set, and the swipe pass's genres.
    "tagging/genre_set.py": (),
    # tag rows, a hand row's word copied to its file.
    "tagging/rows.py": (),
    # tag suggest.
    "tagging/suggest.py": (),
    # mirror-edits, tag peak, tag energy and the swipe pass's bands.
    "organize/mirror_edits.py": ("_write_tags", "_write_peak"),
    "analysis/head_adopt.py": (),
    # tag second, tag remap, tag retag, tag folder and tag guess: no session record, so the journal.
    "tagging/second.py": (),
    "tagging/remap.py": (),
    "tagging/retag.py": (),
    "tagging/tag.py": (),
    "tagging/guess.py": (),
    # taxonomy alias, and tag campaign's words step.
    "cli/verbs/taxonomy_word.py": (),
    # analyze run, analyze restamp and analyze vocals.
    "analysis/cli.py": (),
    "vocals/cli.py": (),
    # name apply, the title it writes; its rename is below.
    "write/naming_cli.py": (),
}

NO_RECORD = "keeps no session record of its file write"
STAGING = "tags files in staging, and keeps no session record; a landing's rehearsal watches there"

#: Each writer whose write a rehearsal beside it still calls its own.
LEFT = {
    "acquire/bandcamp_cli.py": STAGING,
    "acquire/fallback_cli.py": STAGING,
    "adopt/revert.py": NO_RECORD,
    "core/restore_tags.py": "a restore, which core runs and a feature package may not reach",
    "core/tags.py": "the engine every writer calls",
    "deletion/run.py": "finish_removed notes for its callers; delete review keeps no session record",
}

#: Each module whose rename of a music file is noted, its old name and its new one.
RENAMES_NOTED = {"intake/landing.py", "intake/repair_cli.py", "write/naming_cli.py"}

#: Each whose rename a rehearsal beside it still calls its own.
RENAMES_LEFT = {
    "acquire/bandcamp.py": STAGING,
    "acquire/bandcamp_cli.py": STAGING,
    "deletion/trash.py": "into the Trash and back, which the callers above note or do not",
    "intake/convert.py": "a staged file converted in place, its original kept aside",
    "intake/one_recording.py": "a staged copy set aside, out of the folder watched",
    "intake/shelve.py": "renames a whole folder, which no file's step names",
    "modules/tools/master_split.py": "the parts of a master, each a new file",
}

#: Each that renames no music file: state, a report, a record, a cache, a name at the provider.
RENAMES_NO_MUSIC = {
    "acquire/isrc_cache.py", "analysis/artifacts.py", "core/config.py", "core/jobs.py",
    "intake/beside.py", "intake/fetch.py", "intake/imported_cli.py", "intake/rehearsal.py",
    "intake/rehearsal_rule.py", "label/cli.py", "master/cli.py", "modules/outbound/pairs.py",
    "modules/outbound/tidal_account.py", "modules/tools/backup_stores.py", "swipe/clips.py",
}


def _called(node: ast.AST) -> str:
    """The name one call is made by, or empty."""
    if not isinstance(node, ast.Call):
        return ""
    return getattr(node.func, "attr", None) or getattr(node.func, "id", None) or ""


def _writes(node: ast.AST) -> bool:
    return _called(node) in WRITES


def _renames(node: ast.AST) -> bool:
    """Whether one call renames a file, ``str.replace`` and ``dataclasses.replace`` told apart."""
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
        return False
    on = getattr(node.func.value, "id", "")
    if node.func.attr == "replace":
        return on == "os" or (on != "dataclasses" and len(node.args) == 1 and not node.keywords)
    return node.func.attr == "rename" or (on, node.func.attr) == ("shutil", "move")


def _modules(calls) -> set[str]:
    return {
        named for path in SRC.rglob("*.py")
        if not (named := path.relative_to(SRC).as_posix()).startswith("_vendor/")
        and any(calls(node) for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))))
    }


def _unnoted(tree: ast.AST, through: tuple[str, ...] = (), calls=_writes, notes=NOTES) -> list[int]:
    """The line of each write, and each call to a function ``through``, that neither a ``with``
    taking a note nor one of those functions holds."""
    held = {
        id(inner)
        for node in ast.walk(tree)
        if (isinstance(node, ast.With)
            and any(_called(one.context_expr) in notes for one in node.items))
        or (isinstance(node, ast.FunctionDef) and node.name in through)
        for inner in ast.walk(node)
    }
    return [
        node.lineno for node in ast.walk(tree)
        if (calls(node) or _called(node) in through) and id(node) not in held
    ]


def test_every_writer_of_a_music_file_is_named_as_noting_it_or_as_left():
    assert _modules(_writes) == {*NOTED, *LEFT}
    assert not NOTED.keys() & LEFT.keys()


def test_each_writer_named_as_noting_takes_every_write_inside_a_note():
    for named, through in NOTED.items():
        tree = ast.parse((SRC / named).read_text(encoding="utf-8"))
        assert _unnoted(tree, through) == [], named


def test_every_rename_is_named_as_noted_as_left_or_as_no_music_file():
    named = [*RENAMES_NOTED, *RENAMES_LEFT, *RENAMES_NO_MUSIC]
    assert _modules(_renames) == set(named) and len(named) == len(set(named))


def test_each_rename_named_as_noted_is_inside_a_note_of_both_names():
    for named in RENAMES_NOTED:
        tree = ast.parse((SRC / named).read_text(encoding="utf-8"))
        assert _unnoted(tree, calls=_renames, notes=("brought",)) == [], named


def test_a_rename_is_told_from_a_replaced_word_and_found_outside_a_note():
    source = (
        "with noted(p):\n    os.replace(p, q)\nwith brought(p, q):\n    p.rename(q)\n"
        "p.replace(q)\nword.replace('a', 'b')\ndataclasses.replace(one)\nat.replace(tzinfo=None)\n"
        "shutil.move(p, q)\nreplace(one)\n"
    )
    assert sorted(_unnoted(ast.parse(source), calls=_renames, notes=("brought",))) == [2, 5, 9]


def test_a_write_outside_a_note_is_found():
    source = "with noting(p):\n    tags.write_tags(p, {})\nwith other(p):\n    tags.write_tags(p, {})\n"
    assert _unnoted(ast.parse(source)) == [4]
    source = "def mine(p):\n    tags.write_tags(p, {})\nmine(p)\ntags.write_tags(p, {})\nwith noted(p):\n    mine(p)\n"
    assert _unnoted(ast.parse(source), ("mine",)) == [3, 4]


def test_the_notes_key_is_spelled_once_and_written_by_the_one_module_that_asks_who_is_running():
    """A record carrying a step is believed whatever verb wrote it, so nothing else may write one."""
    holders = {
        path.relative_to(SRC).as_posix() for path in SRC.rglob("*.py")
        if any(one in path.read_text(encoding="utf-8") for one in (
            "swipe_files", "file_steps.KEY", "file_steps.STATE_KEY", "file_steps.jsonl"))
    }
    assert holders == {"intake/file_steps.py", "core/state_files.py"}
