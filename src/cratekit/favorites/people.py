"""Whose a favourite is (U1066): the people and the colour a favourite of each alone takes.

Names only, imported by the swipe store and its phones as well as the colour
rule, so a reader of the answers store loads no write layer.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Mapping

#: The colour names rekordbox stores on ``djmdColor.Commnt``.
PINK_COLOUR_NAME = "Pink"
BLUE_COLOUR_NAME = "Blue"
PURPLE_COLOUR_NAME = "Purple"

#: A general favourite is nobody's in particular.
GENERAL = "general"
PHIL = "phil"
LISA = "lisa"
#: The people a phone can be assigned to, each with the colour a favourite of theirs alone takes.
PERSON_COLOURS: Mapping[str, str] = {PHIL: BLUE_COLOUR_NAME, LISA: PURPLE_COLOUR_NAME}
PEOPLE: tuple[str, ...] = tuple(PERSON_COLOURS)
#: Every kind of favourite a record holds.
KINDS: tuple[str, ...] = (GENERAL, *PEOPLE)

__all__ = [
    "BLUE_COLOUR_NAME", "GENERAL", "KINDS", "LISA", "PEOPLE", "PERSON_COLOURS", "PHIL",
    "PINK_COLOUR_NAME", "PURPLE_COLOUR_NAME",
]
