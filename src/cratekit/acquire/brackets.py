"""The bracket groups a title is written with, each read to its own matching bracket (U1200).

The one reader for the title split and the Discogs question. A group may hold
brackets of its own, ``Magma (Mira (Berlin) Remix)``, but only in a title whose
brackets all balance, each closed by its own kind. In any other title a group
is one with no bracket inside it, so a stray bracket never widens one.

Layer: modules. Standard library only, so the matcher loads nothing more for it.
"""

from __future__ import annotations

from collections.abc import Iterator

#: The bracket pairs whose groups are read; a group of another pair is text. Every
#: pair must balance before one group is read inside another, whichever are read.
ROUND_AND_SQUARE = ("()", "[]")
ROUND = ("()",)


def _groups(text: str, pairs: tuple[str, ...]) -> dict[int, int]:
    """Where each group closes, to where it opens."""
    closer = {pair[0]: pair[1] for pair in ROUND_AND_SQUARE}
    read = {pair[0] for pair in pairs}
    held: list[int] = []
    nested: dict[int, int] = {}
    flat: dict[int, int] = {}
    balanced = True
    last: int | None = None  # the bracket just before this one, when it opens
    for index, character in enumerate(text):
        if character in closer:
            held.append(index)
            if character in read:
                last = index
        elif character in closer.values():
            if any(closer[one] == character for one in read):
                if last is not None:
                    flat[index] = last
                last = None
            if not held or closer[text[held[-1]]] != character:
                balanced = False
            elif text[start := held.pop()] in read:
                nested[index] = start
    return nested if balanced and not held else flat


def trailing_groups(
    title: str, pairs: tuple[str, ...] = ROUND_AND_SQUARE
) -> Iterator[tuple[str, str]]:
    """Each group a title ends with, the last first: the title before it, and its inside."""
    groups = _groups(title, pairs)
    text = title.rstrip()
    while (start := groups.get(len(text) - 1)) is not None:
        inside = text[start + 1 : -1].strip()
        text = text[:start].rstrip()
        yield text, inside


def every_group(text: str) -> tuple[str, ...]:
    """The inside of every group anywhere in ``text``, a group within a group too, in order."""
    groups = _groups(text, ROUND_AND_SQUARE)
    return tuple(text[start + 1 : end] for end, start in sorted(groups.items(), key=lambda at: at[1]))


__all__ = ["ROUND", "ROUND_AND_SQUARE", "every_group", "trailing_groups"]
