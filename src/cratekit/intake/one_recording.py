"""One recording a pass downloaded from two releases keeps one copy (U1198).

Two releases of one recording download as two files that render to one name, and
``name apply`` holds both back rather than choose. ``crate sync land`` settles
them here, on that refusal alone, so the verb run by hand is untouched.

A SAME NAME IS NEVER READ AS THE SAME RECORDING. A group of files held for one
name is settled only when all of this holds, and is otherwise left where it is,
with why, for the refusal as it stood:

1. every file of it, one already holding the name included, is a finished item
   of the pass's own download at its download path, never a file from outside;
2. the kept file alone answers every row of the pass that asked for any of
   them, by the match rule the playlists, the hearts and the next pass's library
   reading use, so each playlist holds it and no pass downloads the other again;
3. every file decodes whole, and to the same samples, rate and channels;
4. the collection, read fresh, references none of them.

THE KEPT COPY is the one with the earliest release date in its date tag, a file
with none last, then the lower provider id. The others are RENAMED into a folder
beside the staging folder, ``<staging>-duplicates/<pass>/``, never copied, never
deleted, never over a file there and never into the music folder.

Layer: modules. The decoder is imported where it is called, since the analysis
package is toggleable and this one is not.
"""

from __future__ import annotations

import os
import re
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cratekit.acquire import cli as acquire_cli
from cratekit.acquire import match, match_cli
from cratekit.core import config, jobs, locations, naming, tags
from cratekit.intake import account_playlists, beside
from cratekit.write import naming_cli

#: What the staging folder's name gains to name the folder copies are set aside in.
ASIDE_SUFFIX = "-duplicates"

#: The key a pass's summary names what was settled under.
SET_ASIDE_KEY = "set_aside"

#: The part of a date tag that is a release date: a year, a month, a day.
_RELEASED = re.compile(r"\d{4}(?:-\d{2}(?:-\d{2})?)?")


@dataclass(frozen=True, slots=True)
class Copy:
    """One file of a group: where it is, the provider's id for it and its release date."""

    path: Path
    ref: str
    released: str

    @property
    def rank(self) -> tuple[Any, ...]:
        """The rule the kept copy is chosen by, lowest first."""
        numbered = (0, int(self.ref), "") if self.ref.isdecimal() else (1, 0, self.ref)
        return (not self.released, self.released, *numbered)

    def said(self) -> str:
        return f"{self.path.name} (id {self.ref}, released {self.released or 'undated'})"


@dataclass(frozen=True, slots=True)
class Settled:
    """One recording settled: the copy kept, and each copy set aside with where it went."""

    kept: Copy
    aside: tuple[tuple[Copy, Path], ...]

    def sentence(self) -> str:
        moved = "; ".join(f"{copy.said()} is now {where}" for copy, where in self.aside)
        return (
            f"one recording was downloaded from {len(self.aside) + 1} releases, its decoded "
            f"audio equal: kept {self.kept.said()}, and set aside, not deleted: {moved}"
        )

    def to_json(self) -> dict[str, Any]:
        return {
            "kept": {"file": self.kept.path.name, "id": self.kept.ref,
                     "released": self.kept.released},
            "aside": [
                {"file": copy.path.name, "id": copy.ref, "released": copy.released,
                 "moved_to": str(where)}
                for copy, where in self.aside
            ],
        }


@dataclass(frozen=True, slots=True)
class Left:
    """A group left as it was, or what of it a failed move left, and why."""

    files: tuple[str, ...]
    why: str

    def sentence(self) -> str:
        return f"{', '.join(self.files)} take one name and were left in place: {self.why}"


@dataclass(slots=True)
class Outcome:
    settled: list[Settled] = field(default_factory=list)
    left: list[Left] = field(default_factory=list)


class _Unsettled(Exception):
    """Why a group is left as it is."""


def aside_folder(cfg: config.Config, pass_name: str) -> Path:
    """Where the copies ``pass_name`` sets aside go, beside the staging folder."""
    staging = beside.resolved(cfg.paths.download_staging)
    return staging.with_name(f"{staging.name}{ASIDE_SUFFIX}") / pass_name


def settle(
    cfg: config.Config, pass_name: str, own: Collection[str], items: Iterable[Mapping[str, Any]]
) -> Outcome:
    """Settle each group of the naming plan's held ``items`` that is one recording.

    ``own`` is the pass's own download jobs. Nothing raises: a group that cannot
    be shown to be one recording is left, with why.
    """
    outcome = Outcome()
    for paths, why in _groups(items):
        moved: list[tuple[Copy, Path]] = []
        kept: Copy | None = None
        try:
            if why:
                raise _Unsettled(why)
            copies, asked = _own(cfg, pass_name, own, paths)
            kept, *others = sorted(copies, key=lambda one: one.rank)
            seen = {copy.path: beside.identity(copy.path) for copy in copies}
            _answers(cfg, kept, copies, asked)
            _same_audio(copies)
            _unreferenced(cfg, paths)
            folder = _folder(cfg, pass_name)
            for copy in others:
                if any(beside.identity(path) != was for path, was in seen.items()):
                    raise _Unsettled("a file changed while they were compared")
                moved.append((copy, _move(copy.path, folder)))
                del seen[copy.path]
        except Exception as exc:  # noqa: BLE001 - whatever fails, the naming verb's refusal stands
            named = [path.name for path in paths if path not in {one.path for one, _to in moved}]
            outcome.left.append(Left(tuple(named), str(exc) or type(exc).__name__))
        if moved and kept is not None:
            outcome.settled.append(Settled(kept=kept, aside=tuple(moved)))
    return outcome


def _groups(items: Iterable[Mapping[str, Any]]) -> list[tuple[list[Path], str]]:
    """The files held back for each name, one already holding it included, and
    why a group cannot be asked about at all."""
    planned = [item for item in items if item.get("path")]
    held: dict[str, tuple[Path, list[Path]]] = {}
    for item in planned:
        if item.get("action") == naming_cli.COLLIDES and item.get("to"):
            path = Path(str(item["path"]))
            target = path.with_name(str(item["to"]))
            key = locations.norm_for_compare(str(target)).casefold()
            held.setdefault(key, (target, []))[1].append(path)
    moving = {str(item["path"]) for item in planned}
    groups: list[tuple[list[Path], str]] = []
    for target, paths in held.values():
        why = ""
        if target.exists() and not any(target.samefile(path) for path in paths if path.exists()):
            # A file with a name of its own to take is not one that renders to this one.
            if str(target) in moving:
                why = f"{target.name} is held by a file with another name to take"
            paths = [*paths, target]
        groups.append((paths, why))
    return groups


def _own(
    cfg: config.Config, pass_name: str, own: Collection[str], paths: Sequence[Path]
) -> tuple[list[Copy], list[match.Wanted]]:
    """Each file as the pass's own download of one item, and every row that download was asked for."""
    refs: dict[Path, set[str]] = {}
    listed: set[str] = set()
    with jobs.open_store() as store:
        for job_id in sorted(own):
            listed.add(str((jobs.get(store, job_id).payload or {}).get(acquire_cli.LIST) or ""))
            for item in jobs.items(store, job_id):
                if item.state is jobs.ItemState.DONE and item.artifact:
                    refs.setdefault(beside.resolved(item.artifact), set()).add(str(item.item_id))
    copies = []
    for path in paths:
        found = refs.get(beside.resolved(path), set())
        if path.is_symlink() or len(found) != 1:
            raise _Unsettled(f"{path.name} is not a download of this pass at its download name")
        date = _RELEASED.match((tags.read_tag(path, "date") or "").strip())
        copies.append(Copy(path=path, ref=next(iter(found)), released=date[0] if date else ""))
    if len({beside.resolved(copy.path) for copy in copies}) < 2:
        raise _Unsettled("only one file is there to compare")
    # The list's rows, which hold what an earlier pass left owed too, and the
    # playlists' and the hearts' own, which the landing files by.
    asked = [row for one in sorted(listed - {""}) for row in match_cli.read_list(Path(one))]
    asked += [row for one in account_playlists.sources(cfg, pass_name) for row in one.wanted]
    asked += [row.wanted for row in account_playlists.hearts(cfg, pass_name)]
    return copies, asked


def _answers(
    cfg: config.Config, kept: Copy, copies: Sequence[Copy], asked: Iterable[match.Wanted]
) -> None:
    """Refuse unless ``kept`` alone answers every row any of ``copies`` answers or was fetched for."""
    template = match_cli.library_template(cfg)
    refs = {copy.ref for copy in copies}
    by_any = account_playlists.answering([copy.path for copy in copies], template)
    by_kept = account_playlists.answering([kept.path], template)
    for row in asked:
        if (str(row.ref or "") in refs or by_any(row)) and not by_kept(row):
            raise _Unsettled(
                f"{kept.path.name} alone would not answer {row.artist} - {row.title}, which "
                f"the pass asked for"
            )


def _same_audio(copies: Sequence[Copy]) -> None:
    from cratekit.analysis import decode  # noqa: PLC0415 - a toggleable package's decoder

    digests = set()
    for copy in copies:
        try:
            digests.add(decode.pcm_digest(copy.path))
        except (decode.DecoderMissing, decode.DecodeFailed) as exc:
            raise _Unsettled(f"{copy.path.name} could not be decoded ({exc})") from exc
        if len(digests) > 1:
            raise _Unsettled("their decoded audio differs, so they are not one recording")


def _unreferenced(cfg: config.Config, paths: Sequence[Path]) -> None:
    """Refuse while the collection references a file, or cannot be read to say."""
    referenced = naming_cli.referenced_keys(cfg, renaming=paths)
    for path in paths:
        if naming_cli.is_referenced(path, referenced):
            raise _Unsettled(f"the rekordbox collection references {path.name}")


def _folder(cfg: config.Config, pass_name: str) -> Path:
    """The folder to set aside in, made, never one the library is read from."""
    folder = aside_folder(cfg, pass_name)
    music = beside.resolved(Path(cfg.library.root) / cfg.library.music_dir)
    if folder == music or music in folder.parents:
        raise _Unsettled(f"{folder}, where a copy is set aside, is inside the music folder {music}")
    config.mkdir_mounted(folder, what="the folder for copies set aside")
    return folder


def _move(path: Path, folder: Path) -> Path:
    """Rename ``path`` into ``folder`` under its own name, never over a file there."""
    target = folder / path.name
    if not naming.claim_target(target):
        raise _Unsettled(f"{target} is already there")
    try:
        os.rename(path, target)
    except OSError:
        target.unlink(missing_ok=True)
        raise
    return target


__all__ = [
    "ASIDE_SUFFIX", "SET_ASIDE_KEY", "Copy", "Left", "Outcome", "Settled", "aside_folder", "settle",
]
