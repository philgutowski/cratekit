"""Who carries the vox My Tag: the one reader every path that files a vocal sub asks.

U127 gave the vocal sub to the ``vox`` My Tag (R-841). Adoption files by it,
since R-2056 so do the derivation the convergence check, ``tree rebuild`` and
``route resort`` share, and since R-2062 the account's mirror edits and
``route inbox``, so a membership one verb wrote by the tag is never another
verb's leftover. The export bridge alone reads no database and files by the
score. THE ONE READER, here in the write layer because the
rebuild cannot import adoption; adoption reads it through
:mod:`cratekit.adopt.placements` and the native landing reads it back after
its commit.

The names are the ones ``metadata mytags-vocals`` and the landing write the
tag under, a value inside a category, defined in :mod:`metadata_cli` and read
here: this module imports that one and not the other way, so the doctor's
help, which loads that module, loads no module more for this one.

Layer: write. It reads one open handle and writes nothing.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from cratekit.core import rb_writer
from cratekit.write.metadata_cli import CATEGORY as CATEGORY
from cratekit.write.metadata_cli import VALUE_FEMALE as VALUE_FEMALE
from cratekit.write.metadata_cli import VALUE_MALE as VALUE_MALE
from cratekit.write.metadata_cli import VALUE_VOX as VALUE_VOX

_ORIGIN = ("write", "vox_tag")


def _removed(row: Any, what: str) -> bool:
    """Whether rekordbox removed one My Tag row, through the one read of the marker."""
    return rb_writer.soft_deleted(
        row,
        message=(
            f"the {what} row {getattr(row, 'ID', '?')!r} cannot say whether "
            f"rekordbox removed it, and treating that as live would file a "
            f"track under a vocal sub for a tag nobody can see on it"
        ),
        origin=_ORIGIN,
        detail={"row": str(getattr(row, "ID", "")), "kind": what},
    )


def _categories(db: Any) -> set[str]:
    """Every live category of the category name, by identifier."""
    return {str(tag.ID) for tag in db.get_my_tag(Name=CATEGORY) if not _removed(tag, "My Tag")}


def vox_tagged(db: Any) -> frozenset[str] | None:
    """Every track carrying the vox My Tag, or None when the library has no such tag.

    A value of the vox name inside a category of the category name: the same
    value under another category is another tag. NONE IS NOT THE EMPTY SET, a
    library with the tag and nothing carrying it, and adoption's plan tells
    them apart.

    NOT THE WRITER'S FIND, AND THE DIFFERENCE IS THE MARKER.
    :func:`cratekit.core.rb_writer.ensure_my_tag_value` takes the first
    category of the name and reads no soft delete marker; that half is in the
    ledger as a residual. A ROW REKORDBOX REMOVED IS NOT A TAG (R-758): a
    removed association is a tag a person took off. A row that cannot say
    whether it was removed refuses, through the one read of the marker.
    """
    categories = _categories(db)
    values = [
        tag
        for tag in db.get_my_tag(Name=VALUE_VOX)
        if str(getattr(tag, "ParentID", "") or "") in categories and not _removed(tag, "My Tag")
    ]
    if not values:
        return None
    return frozenset(
        str(song.ContentID)
        for value in values
        for song in db.get_my_tag_songs(MyTagID=str(value.ID))
        if not _removed(song, "My Tag association")
    )


def vocal_carriers(db: Any) -> dict[str, frozenset[str]] | None:
    """Which of the three vocal values every row carries, read once for the whole
    library (U1026), or None when the library has no live category of the
    category name, which says nothing about any row. A row carrying none is absent.
    Read as :func:`vox_tagged` reads the one."""
    categories = _categories(db)
    if not categories:
        return None
    found: dict[str, set[str]] = {}
    for name in (VALUE_VOX, VALUE_MALE, VALUE_FEMALE):
        for value in db.get_my_tag(Name=name):
            if str(getattr(value, "ParentID", "") or "") not in categories or _removed(value, "My Tag"):
                continue
            for song in db.get_my_tag_songs(MyTagID=str(value.ID)):
                if not _removed(song, "My Tag association"):
                    found.setdefault(str(song.ContentID), set()).add(name)
    return {key: frozenset(value) for key, value in found.items()}


def taken_off_by_hand(cfg: Any, db: Any) -> dict[str, frozenset[str]]:
    """Each row's vocal values a person took off by hand in rekordbox since Cratekit
    last left or saw it (U1026): in its baseline and no longer carried. No writer
    adds one back, ``mytags-vocals`` and ``swipe apply`` alike. An unreadable
    baseline refuses; a row with none, or a database gone backward, has none."""
    from cratekit.write import row_baseline

    baseline = row_baseline.read(cfg, db)
    if baseline.went_backward:
        return {}
    carriers = vocal_carriers(db) or {}
    found: dict[str, frozenset[str]] = {}
    for content_id, was in baseline.values[row_baseline.VOCALS].items():
        gone = frozenset(was) - carriers.get(content_id, frozenset())
        if gone:
            found[content_id] = gone
    return found


def vocal_values(db: Any, content_ids: Iterable[str]) -> dict[str, frozenset[str]]:
    """Which of the three vocal values, ``vox`` and the two genders, each named row carries (U999).

    Read as :func:`vox_tagged` reads the one: a value of the name inside a
    category of the category name, live rows only, and a row that cannot say
    whether it was removed refuses. A row carrying none is absent.
    """
    wanted = {str(one) for one in content_ids}
    categories = _categories(db)
    found: dict[str, set[str]] = {}
    for name in (VALUE_VOX, VALUE_MALE, VALUE_FEMALE):
        for value in db.get_my_tag(Name=name):
            if str(getattr(value, "ParentID", "") or "") not in categories or _removed(value, "My Tag"):
                continue
            for content_id in sorted(wanted):
                for song in db.get_my_tag_songs(MyTagID=str(value.ID), ContentID=content_id):
                    if not _removed(song, "My Tag association"):
                        found.setdefault(content_id, set()).add(name)
    return {key: frozenset(value) for key, value in found.items()}
