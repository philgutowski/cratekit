"""What a like and a dislike do, from the library's settings and the phone's cap (U1003).

THE ONE RULE, called for every waiting answer, so it lives in one place: a
dislike removes only when the library's ``swipe.dislike`` says ``remove`` AND
the phone that sent it is capped ``remove``; anything weaker marks, which
removes nothing and puts the track in Disliked. A like puts the track in Liked
only when ``swipe.like`` says ``playlist``, and otherwise records and writes
nothing. Both are read when the answers are applied, never when they were
recorded, so a cap lowered while an answer waits governs it.

A phone paired before caps existed carries none and reads as ``mark``: no phone
gains the power to remove without someone saying so. An answer from a phone id
no pairing holds can come only from ``crate swipe record`` on the Mac, run by
the person who owns the library, so no cap weakens it and the setting alone
decides.

Pure: no store, no database, no clock. Layer: modules.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from cratekit.core import config
from cratekit.swipe.answers import Kind

#: What a like can do: record only, or also sit in Liked.
LIKE_KEEP = "keep"
LIKE_PLAYLIST = "playlist"
LIKES = (LIKE_KEEP, LIKE_PLAYLIST)

#: What a dislike can do, and what a phone may be capped at: remove, or only mark.
REMOVE = "remove"
MARK = "mark"
DISLIKES = (REMOVE, MARK)
CAPS = DISLIKES

#: The cap a phone paired before caps existed reads as.
UNRECORDED_CAP = MARK


@dataclass(frozen=True, slots=True)
class Settings:
    """The library's two settings, the shipped values by default."""

    like: str = LIKE_KEEP
    dislike: str = REMOVE


def settings_of(cfg: config.Config) -> Settings:
    """The library's settings as its configuration declares them."""
    return Settings(like=cfg.swipe.like, dislike=cfg.swipe.dislike)


@dataclass(frozen=True, slots=True)
class Context:
    """Everything the rule reads besides the answer, read when a pass plans.

    ``caps`` holds every paired phone, revoked ones included; ``playlists`` the
    ids of each playlist Cratekit recorded making, by role. ``people`` (U1066)
    holds each phone assigned to a person, and ``favoured`` the people
    Cratekit's record says favourited each row, so a favourite's colour is
    decided on the plan, the rehearsal and the write handle alike.
    """

    settings: Settings = field(default_factory=Settings)
    caps: Mapping[str, str] = field(default_factory=dict)
    playlists: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    people: Mapping[str, str] = field(default_factory=dict)
    favoured: Mapping[str, tuple[str, ...]] = field(default_factory=dict)

    def cap(self, phone: str) -> str | None:
        """The phone's cap, or None for a phone id no pairing holds."""
        return self.caps.get(phone)

    def person(self, phone: str) -> str | None:
        """The person the phone is assigned to, or None for one assigned to nobody."""
        return self.people.get(phone)


def weaker(setting: str, cap: str | None) -> str:
    """The weaker of the library's dislike setting and the phone's cap."""
    return REMOVE if setting == REMOVE and cap in (REMOVE, None) else MARK


def does(kind: Kind, settings: Settings, cap: str | None) -> str:
    """What one answer does when applied: ``remove`` or ``mark`` for a dislike,
    ``playlist`` or ``keep`` for a like, and empty for any other kind."""
    if kind is Kind.DISLIKE:
        return weaker(settings.dislike, cap)
    if kind is Kind.LIKE:
        return LIKE_PLAYLIST if settings.like == LIKE_PLAYLIST else LIKE_KEEP
    return ""


__all__ = [
    "CAPS", "Context", "DISLIKES", "LIKES", "LIKE_KEEP", "LIKE_PLAYLIST", "MARK", "REMOVE",
    "Settings", "UNRECORDED_CAP", "does", "settings_of", "weaker",
]
