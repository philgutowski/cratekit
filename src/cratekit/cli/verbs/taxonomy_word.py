"""``crate taxonomy alias`` and ``crate taxonomy folder``: a genre word answered in one command (U194).

``taxonomy alias WORD GENRE`` adds the word to a genre folder's tagging aliases
and retags every audio file whose one genre is the word, in any case; a word
that is the folder's own name in another case only retags (R-1184).
``taxonomy folder WORD`` adds a top level genre folder named the word, so its
files route there with nothing rewritten.

The order is the upgrade's (U132): plan, gate over the digest, plan again and
refuse as stale, keep the old copy, write atomically and read back. Files are
written after the copy, each read before and after, so a run stopped part way
is finished by the next. The digest names each file by its path under the
folder walked, so a rehearsal on a disposable copy matches the live plan.
"""

from __future__ import annotations

import argparse
from contextlib import nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from cratekit.cli import gates, output, registry
from cratekit.cli.output import Envelope
from cratekit.cli.verbs import taxonomy as upgrade_cli
from cratekit.core import active_taxonomy, config, tags, taxonomy, taxonomy_upgrade
from cratekit.core import taxonomy_word as word_edit
from cratekit.core.cause import Outcome, refuse
from cratekit.core.exit_codes import Remedy
from cratekit.tagging import file_half
from cratekit.tagging.tag import audio_files, file_genres
from cratekit.tagging.tag import relative as relative_to

if TYPE_CHECKING:  # pragma: no cover
    from cratekit.cli import Context
    from cratekit.intake import file_steps

#: The two gates, explicit: the copy is the declaration every verb routes by.
ALIAS_GATE = "taxonomy.alias.apply"
FOLDER_GATE = "taxonomy.folder.apply"

#: The notes the verbs carry on their warnings channel.
ALIAS_SAVED = "taxonomy-alias-saved"
FILES_RETAGGED = "taxonomy-alias-retagged"
FILES_LEFT = "taxonomy-alias-left-alone"
FILES_NOT_READ = "taxonomy-alias-file-not-read"
NOTHING_TO_DO = "taxonomy-alias-nothing-to-do"
FOLDER_MADE = "taxonomy-folder-made"
FOLDER_ALREADY = "taxonomy-folder-already-declared"

#: What a file of the alias's plan is, as its item says.
WRITE = "write"
LEFT = "left"
UNREAD = "unread"

#: Why a file carrying the word is left: it carries another genre too.
SEVERAL_GENRES = "several-genres"

#: The verbs a run that wrote names, for the rows and for the tree.
ROWS_FOLLOW = "crate tag rows"
TREE_FOLLOWS = "crate route resort"

#: How many files a sentence names. The items carry every one.
_NAMED = 5

#: How several genre values on one file are shown as one string.
_JOINED = " | "

_ORIGIN = ("cli", "verbs", "taxonomy_word")


# ---------------------------------------------------------------------------
# Arguments
# ---------------------------------------------------------------------------


def build_alias(parser: argparse.ArgumentParser, entry: registry.Entry) -> None:
    del entry
    parser.add_argument("word", help="the genre word the taxonomy has no place for, as the files carry it")
    parser.add_argument("genre", help="the genre folder it means, by its name or its id")
    parser.add_argument(
        "--folder",
        default=None,
        metavar="FOLDER",
        help=(
            "retag the files under this folder rather than every file under the "
            "library root; any folder of audio may be named"
        ),
    )
    parser.set_defaults(_handler=taxonomy_alias_verb)


def build_folder(parser: argparse.ArgumentParser, entry: registry.Entry) -> None:
    del entry
    parser.add_argument("word", help="the genre word to make a genre folder of its own, as the files carry it")
    parser.add_argument(
        "--like",
        default=None,
        metavar="GENRE",
        help=(
            "the genre folder whose family, tempo window and rating it takes; by "
            "default the one the word's tracks are filed in now"
        ),
    )
    parser.set_defaults(_handler=taxonomy_folder_verb)


def _gate(entry: registry.Entry, name: str) -> registry.GateSpec:
    for spec in entry.gates:
        if spec.name == name:
            return spec
    raise RuntimeError(f"registry entry {entry.name!r} declares no gate {name!r}")


# ---------------------------------------------------------------------------
# The plan of an answer
# ---------------------------------------------------------------------------


def _refused(exc: word_edit.Refused, word: str) -> Exception:
    """A refusal of the word or the genre, before anything is written."""
    if exc.why == word_edit.NO_SUCH_GENRE:
        reason, steps = "taxonomy-genre-unknown", ("name a genre folder the taxonomy declares",)
    elif exc.why in (word_edit.NOT_EDITABLE, word_edit.WOULD_NOT_LOAD):
        reason, steps = "config-unusable", ("make the edit by hand, as the message says",)
    else:
        reason, steps = "taxonomy-word-refused", (
            "leave the word as it is, or answer another word the warning named",
        )
    if exc.step:
        # The refusal's own next move, where leaving the word is not the answer
        # (R-1184).
        steps = (exc.step,)
    return refuse(
        reason,
        f"{exc}; nothing was written",
        steps=steps,
        origin=_ORIGIN,
        detail={"word": word, "why": exc.why, "problems": list(exc.problems)},
    )


def _edit(cfg: config.Config, plan_it) -> tuple[Path, word_edit.Edit]:
    """The copy's path and the planned edit, refusing a copy that does not load or an answer that cannot be written."""
    path, text = active_taxonomy.read_text(cfg)
    if text is None:
        raise refuse(
            "config-unusable",
            f"this library has no active taxonomy copy at {path}, so there is nothing to "
            f"answer the word in; setup makes one",
            remedy=Remedy.RUN_SETUP,
            origin=_ORIGIN,
            detail={"path": str(path)},
        )
    try:
        return path, plan_it(text)
    except taxonomy.TaxonomyError as exc:
        raise refuse(
            "config-unusable",
            f"the active taxonomy copy at {path} is not usable: {exc}; it is repaired by "
            f"hand before a word can be answered in it",
            remedy=Remedy.FIX_CONFIG_VALUES,
            origin=_ORIGIN,
            detail={"path": str(path)},
        ) from exc


@dataclass(frozen=True, slots=True)
class FileItem:
    """One audio file carrying the word: written, left, or not read."""

    path: Path
    relative: str
    change: str
    current: str = ""
    reason: str = ""

    def to_json(self, wanted: str) -> dict[str, str]:
        out = {"kind": "file", "path": self.relative, "change": self.change, "current": self.current}
        if self.change == WRITE:
            out["wanted"] = wanted
        if self.reason:
            out["reason"] = self.reason
        return out


@dataclass(frozen=True, slots=True)
class Files:
    """Every audio file under the folder walked that carries the word, by what happens to it."""

    root: Path
    items: tuple[FileItem, ...] = ()
    read: int = 0

    def of(self, change: str) -> tuple[FileItem, ...]:
        return tuple(item for item in self.items if item.change == change)


def carrying(root: Path, word: str, display: str) -> Files:
    """The files under ``root`` whose genre is ``word``, in any case.

    One genre and only the word is a file to write. A file carrying another
    genre too is left and listed, since which was meant is not this verb's to
    say, and an unreadable file is listed as not read. A file already carrying
    ``display`` is answered and not listed.
    """
    folded = word.casefold()
    items: list[FileItem] = []
    read = 0
    for path in audio_files(root):
        relative = relative_to(path, root)
        values = file_genres(path)
        if values is None:
            items.append(FileItem(path=path, relative=relative, change=UNREAD))
            continue
        read += 1
        if not any(value.casefold() == folded for value in values):
            continue
        current = _JOINED.join(values)
        if len(values) == 1:
            if values[0] != display:
                items.append(FileItem(path=path, relative=relative, change=WRITE, current=current))
            continue
        items.append(FileItem(path=path, relative=relative, change=LEFT, current=current, reason=SEVERAL_GENRES))
    return Files(root=root, items=tuple(items), read=read)


def _alias_payload(edit: word_edit.Edit, files: Files) -> dict[str, Any]:
    listed: list[dict[str, Any]] = []
    if edit.writes:
        listed.append(
            {"kind": "tag_alias", "bucket": edit.bucket_id, "word": edit.word.lower(), "change": "add"}
        )
    listed += [item.to_json(edit.display) for item in files.items]
    return {
        "digest": output.digest_of(
            {
                "before": taxonomy.template_digest(edit.before),
                "after": taxonomy.template_digest(edit.after),
                "items": listed,
            }
        ),
        "items": listed,
        "totals": {
            "word": edit.word,
            "bucket": edit.bucket_id,
            "genre": edit.display,
            "alias_added": edit.writes,
            "files_read": files.read,
            "write": len(files.of(WRITE)),
            "left": len(files.of(LEFT)),
            "unread": len(files.of(UNREAD)),
        },
        "chunk": None,
    }


def _named(items: tuple[FileItem, ...]) -> str:
    shown = ", ".join(item.relative for item in items[:_NAMED])
    more = len(items) - _NAMED
    return shown + (f" and {more} more" if more > 0 else "")


def file_notes(files: Files) -> list[dict[str, str]]:
    notes = []
    left = files.of(LEFT)
    if left:
        notes.append(
            {
                "code": FILES_LEFT,
                "message": (
                    f"{len(left)} file(s) carry the word beside another genre and were "
                    f"left as they are: {_named(left)}"
                ),
            }
        )
    unread = files.of(UNREAD)
    if unread:
        notes.append(
            {
                "code": FILES_NOT_READ,
                "message": (
                    f"{len(unread)} audio file(s) under {files.root} could not be read, so "
                    f"whether they carry the word is not known: {_named(unread)}"
                ),
            }
        )
    return notes


def library_root(cfg: config.Config, folder: str | None) -> Path:
    root = Path(folder).expanduser().absolute() if folder else Path(cfg.library.root)
    if not root.is_dir():
        raise refuse(
            "source-missing",
            f"{root} is not a folder, so there are no files to retag; nothing was written",
            steps=("name a folder of the library's audio, or leave --folder out",),
            origin=_ORIGIN,
            detail={"folder": str(root)},
        )
    return root


# ---------------------------------------------------------------------------
# The alias
# ---------------------------------------------------------------------------


@dataclass
class _Written:
    written: list[FileItem] = field(default_factory=list)
    moved: list[FileItem] = field(default_factory=list)
    failed: list[FileItem] = field(default_factory=list)
    wrong: list[FileItem] = field(default_factory=list)


def _retag(
    items: tuple[FileItem, ...], display: str, noting: file_steps.Noting = nullcontext
) -> _Written:
    """Write ``display`` onto each file, read again before and read back after.

    A moved file is left, an unwritable one untouched, and one that does not
    read back named apart; nothing raises for one file, so the rest go on.
    REFUSED WHILE A REHEARSAL HOLDS THE FILE HALF (U1195).
    ``noting`` is what notes each file written, for a rehearsal that watches its folder
    beside it (:mod:`cratekit.intake.file_steps`).
    """
    file_half.assert_free(len(items))
    done = _Written()
    for item in items:
        if file_genres(item.path) != (item.current,):
            done.moved.append(item)
            continue
        with noting(item.path):
            took = tags.write_genre(item.path, display)
        if not took:
            done.failed.append(item)
            continue
        if file_genres(item.path) != (display,):
            done.wrong.append(item)
            continue
        done.written.append(item)
    return done


def edit_alias(text: str, word: str, genre: str) -> word_edit.Edit:
    """The alias's edit of the copy's text, or the verb's own refusal of it."""
    try:
        return word_edit.alias(text, word, genre)
    except word_edit.Refused as exc:
        raise _refused(exc, word) from exc


@dataclass(frozen=True, slots=True)
class AliasPlan:
    """An alias planned: the copy, the edit of it, and every file carrying the word."""

    path: Path
    root: Path
    edit: word_edit.Edit
    files: Files

    @property
    def data(self) -> dict[str, Any]:
        return _alias_payload(self.edit, self.files)

    @property
    def writes(self) -> bool:
        """Whether applying it saves an alias or retags a file."""
        return self.edit.writes or bool(self.files.of(WRITE))


def plan_alias(cfg: config.Config, word: str, genre: str, folder: str | None = None) -> AliasPlan:
    """The alias of ``word`` to ``genre`` and the files it retags, writing nothing.

    The one plan, shared with ``tag campaign`` (U294).
    """
    root = library_root(cfg, folder)
    path, edit = _edit(cfg, lambda text: edit_alias(text, word, genre))
    return AliasPlan(path=path, root=root, edit=edit, files=carrying(root, edit.word, edit.display))


def apply_alias(
    cfg: config.Config, spec: registry.GateSpec, run_id: str, planned: AliasPlan,
    *, files: bool = True,
) -> list[dict[str, str]]:
    """Save the alias, then retag its files, each read back; the sentences it says.

    The one apply path, shared with ``tag campaign`` (U294). ``write_copy``
    refuses stale when the copy moved since ``planned`` read it. A file that
    did not take the genre refuses once the rest are written, naming each.
    ``files`` is False for the campaign's rehearsal alone, which saves the alias
    to its area's own copy and retags no file (U1195).
    """
    path, root, fresh = planned.path, planned.root, planned.edit
    sentences: list[dict[str, str]] = []
    if fresh.writes:
        kept, _ending, _raw = upgrade_cli.write_copy(
            cfg, spec, run_id, path, fresh.before, fresh.after, planned.data["digest"], what="answered"
        )
        sentences.append(
            {
                "code": ALIAS_SAVED,
                "message": (
                    f"{fresh.word.lower()!r} is now a tagging alias of {fresh.display} in the "
                    f"copy at {path}, so a catalogue that gives it again is tagged "
                    f"{fresh.display!r}; nothing else the copy declares was changed, and "
                    f"the copy as it was is at {kept}"
                ),
            }
        )

    if not files:
        return sentences
    from cratekit.intake import file_steps  # noqa: PLC0415 - only a retag needs it

    done = _retag(planned.files.of(WRITE), fresh.display, file_steps.noting(cfg))
    if done.moved or done.failed or done.wrong:
        parts = []
        if done.moved:
            parts.append(f"{len(done.moved)} no longer carried what was planned and were left: {_named(tuple(done.moved))}")
        if done.failed:
            parts.append(f"{len(done.failed)} could not be written and are untouched: {_named(tuple(done.failed))}")
        if done.wrong:
            parts.append(f"{len(done.wrong)} were written and do not read back as {fresh.display!r}: {_named(tuple(done.wrong))}")
        steps = [f"run {word_edit.ALIAS_VERB} again, which plans only what still carries the word"]
        if done.written:
            steps.append(f"then {ROWS_FOLLOW}, so the rows of the files that took it follow")
        raise refuse(
            "taxonomy-word-unwritten",
            (
                ("the alias was saved; " if fresh.writes else "")
                + f"{len(done.written)} file(s) were retagged {fresh.display!r} and read back, and "
                + "; ".join(parts)
            ),
            steps=tuple(steps),
            origin=_ORIGIN,
            detail={
                "written": [item.relative for item in done.written],
                "moved": [item.relative for item in done.moved],
                "failed": [item.relative for item in done.failed],
                "wrong": [item.relative for item in done.wrong],
                "alias_saved": fresh.writes,
            },
        )
    if done.written:
        sentences.append(
            {
                "code": FILES_RETAGGED,
                "message": (
                    f"{len(done.written)} file(s) under {root} carrying {fresh.word!r} were "
                    f"retagged {fresh.display!r} and read back; run {ROWS_FOLLOW} so their "
                    f"rows follow, then {TREE_FOLLOWS} to file them in {fresh.display}"
                ),
            }
        )
    return sentences


def taxonomy_alias_verb(ctx: "Context") -> Envelope:
    """Plan the alias and the files, ask, write the copy, then the files."""
    cfg = upgrade_cli._load()
    args = ctx.args
    folder = getattr(args, "folder", None)
    planned = plan_alias(cfg, args.word, args.genre, folder)
    path, root, edit, files = planned.path, planned.root, planned.edit, planned.files
    data = planned.data
    notes = file_notes(files)
    if not planned.writes:
        return ctx.envelope(
            data=data,
            outcome=Outcome.NO_OP,
            warnings=[
                *notes,
                {
                    "code": NOTHING_TO_DO,
                    "message": (
                        (
                            f"{edit.word!r} is the name of the genre folder {edit.display} in "
                            f"another case, which needs no alias, and no file read under "
                            f"{root} carries it alone"
                        )
                        if edit.own_name
                        else (
                            f"{edit.word!r} is already a tagging alias of {edit.display} in the "
                            f"copy at {path}, and no file read under {root} carries it alone"
                        )
                    )
                    + (", past the files named above that could not be read" if files.of(UNREAD) else ""),
                },
            ],
        )
    spec = _gate(ctx.entry, ALIAS_GATE)
    context = {
        "copy": str(path),
        "word": edit.word,
        "genre": edit.display,
        "bucket": edit.bucket_id,
        "folder": str(root),
    }
    if ctx.gate.require(spec, plan=data, context=context) != "approve":
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=notes)

    # Planned again after the answer, so an answer to a stale plan is refused.
    fresh = plan_alias(cfg, args.word, args.genre, folder)
    if fresh.data["digest"] != data["digest"]:
        raise gates.DecisionStale(spec, ctx.run.run_id, data["digest"], fresh.data["digest"])
    sentences = apply_alias(cfg, spec, ctx.run.run_id, fresh)
    return ctx.envelope(data=data, warnings=[*notes, *sentences])


# ---------------------------------------------------------------------------
# The genre folder
# ---------------------------------------------------------------------------


def _folder_payload(edit: word_edit.Edit) -> dict[str, Any]:
    listed = (
        [
            {
                "kind": taxonomy_upgrade.BUCKET,
                "id": edit.bucket_id,
                "display": edit.display,
                "like": edit.like,
                "change": "add",
            }
        ]
        if edit.writes
        else []
    )
    return {
        "digest": output.digest_of(
            {
                "before": taxonomy.template_digest(edit.before),
                "after": taxonomy.template_digest(edit.after),
                "items": listed,
            }
        ),
        "items": listed,
        "totals": {"word": edit.word, "bucket": edit.bucket_id, "like": edit.like, "buckets": len(listed)},
        "chunk": None,
    }


def edit_folder(text: str, word: str, like: str | None = None) -> word_edit.Edit:
    """The genre folder's edit of the copy's text, or the verb's own refusal of it."""
    try:
        return word_edit.folder(text, word, like)
    except word_edit.Refused as exc:
        raise _refused(exc, word) from exc


@dataclass(frozen=True, slots=True)
class FolderPlan:
    """A genre folder planned: the copy and the edit of it."""

    path: Path
    edit: word_edit.Edit

    @property
    def data(self) -> dict[str, Any]:
        return _folder_payload(self.edit)


def plan_folder(cfg: config.Config, word: str, like: str | None = None) -> FolderPlan:
    """The genre folder named ``word``, writing nothing. The verb's plan and the campaign's."""
    path, edit = _edit(cfg, lambda text: edit_folder(text, word, like))
    return FolderPlan(path=path, edit=edit)


def apply_folder(
    cfg: config.Config, spec: registry.GateSpec, run_id: str, planned: FolderPlan
) -> list[dict[str, str]]:
    """Write the copy declaring the folder and read it back; the sentence it says.

    The one apply path, shared with ``tag campaign`` (U294).
    """
    path, fresh = planned.path, planned.edit
    kept, _ending, _raw = upgrade_cli.write_copy(
        cfg, spec, run_id, path, fresh.before, fresh.after, planned.data["digest"], what="answered"
    )
    return [
        {
            "code": FOLDER_MADE,
            "message": (
                f"the copy at {path} now declares the genre folder {fresh.display} "
                f"({fresh.bucket_id}), with the {fresh.like} bucket's family, tempo window "
                f"and rating, and a file whose genre is {fresh.word!r} routes there; run "
                f"{TREE_FOLLOWS} to file the tracks already carrying it. Nothing else the "
                f"copy declares was changed, and the copy as it was is at {kept}"
            ),
        }
    ]


def taxonomy_folder_verb(ctx: "Context") -> Envelope:
    """Plan the genre folder, ask, write the copy, read it back."""
    cfg = upgrade_cli._load()
    args = ctx.args
    like = getattr(args, "like", None)
    planned = plan_folder(cfg, args.word, like)
    path, edit = planned.path, planned.edit
    data = planned.data
    if not edit.writes:
        return ctx.envelope(
            data=data,
            outcome=Outcome.NO_OP,
            warnings=[
                {
                    "code": FOLDER_ALREADY,
                    "message": (
                        f"the copy at {path} already declares the genre folder "
                        f"{edit.display} ({edit.bucket_id}), so nothing was written"
                    ),
                }
            ],
        )
    spec = _gate(ctx.entry, FOLDER_GATE)
    context = {"copy": str(path), "word": edit.word, "bucket": edit.bucket_id, "like": edit.like}
    if ctx.gate.require(spec, plan=data, context=context) != "approve":
        return ctx.envelope(data=data, outcome=Outcome.NO_OP)

    fresh = plan_folder(cfg, args.word, like)
    if fresh.data["digest"] != data["digest"]:
        raise gates.DecisionStale(spec, ctx.run.run_id, data["digest"], fresh.data["digest"])
    return ctx.envelope(data=data, warnings=apply_folder(cfg, spec, ctx.run.run_id, fresh))


__all__ = [
    "ALIAS_GATE",
    "ALIAS_SAVED",
    "FILES_LEFT",
    "FILES_NOT_READ",
    "FILES_RETAGGED",
    "FOLDER_ALREADY",
    "FOLDER_GATE",
    "FOLDER_MADE",
    "NOTHING_TO_DO",
    "AliasPlan",
    "FolderPlan",
    "apply_alias",
    "apply_folder",
    "build_alias",
    "build_folder",
    "carrying",
    "edit_alias",
    "edit_folder",
    "file_notes",
    "library_root",
    "plan_alias",
    "plan_folder",
    "taxonomy_alias_verb",
    "taxonomy_folder_verb",
]
