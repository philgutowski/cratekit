"""The names the favourites are filed under in rekordbox, read below the favourites themselves (U1232).

``favorites`` files a heart by these names, and the rotation of INBOX's Archive,
a feature below it, must know those playlists to leave them out. So the names
live here once, and :mod:`cratekit.favorites.placeholders` and
:mod:`cratekit.favorites.placement` carry them on. It loads no product module
until :func:`source_name` is asked.

Layer: modules.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cratekit.core import taxonomy

#: The rekordbox playlist a heart with no date goes to, the source system's name.
UNDATED = "Undated"

#: A whole quarter label as rekordbox carried it before U145, ``2026-Q4``, by
#: ``fullmatch``. READ ONLY: nothing makes one any more.
QUARTER_LABEL = re.compile(r"\d{4}-Q[1-4]")

#: A whole month label as a placement names it, ``2026-10``, by ``fullmatch``.
MONTH_LABEL = re.compile(r"\d{4}-(?:0[1-9]|1[0-2])")


def is_filing(name: str) -> bool:
    """Whether a playlist beside All Favorites files by date: a month, Undated, a quarter (U146)."""
    text = str(name or "")
    return (
        text == UNDATED
        or MONTH_LABEL.fullmatch(text) is not None
        or QUARTER_LABEL.fullmatch(text) is not None
    )


def source_name(declared: taxonomy.Taxonomy) -> str:
    """The playlist every favourite is in: the class's, else the outbound default.

    ONE CHOOSER FOR THE LANDING AND THE BACKFILL, so the two cannot place a
    heart into two playlists.
    """
    from cratekit.modules.outbound import source
    from cratekit.write import genre_favorites

    sub = genre_favorites.favorites_class(declared)
    if sub is not None and sub.signal_playlist:
        return sub.signal_playlist
    return source.DEFAULT_FAVORITES_PLAYLIST


__all__ = ["MONTH_LABEL", "QUARTER_LABEL", "UNDATED", "is_filing", "source_name"]
