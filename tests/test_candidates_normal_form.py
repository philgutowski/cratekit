"""U1164: a typed row matches the catalogue entry for the same song whatever its credit
or version spelling, by an exact test on one normal form and never a score."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from cratekit.acquire import match
from cratekit.intake import candidates


def _row(line: str) -> match.Wanted:
    (wanted,) = match.read_text_lines(f"{line}\n")
    return wanted


def _hit(ref: str, artist: str, name: str, *, version: str = "", artists=()):
    """A provider hit with a primary artist and, as the provider ships it, every artist."""
    hit = SimpleNamespace(id=ref, name=name, artist={"name": artist}, isrc="")
    if artists:
        hit.artists = [{"name": one} for one in artists]
    if version:
        hit.version = version
    return hit


def _exact(line: str, *hits) -> list[bool]:
    return [one.exact for one in candidates.read_answer(_row(line), hits).candidates]


#: Each rule as a pair that matches: the typed row, then the catalogue's hit.
MATCHING = [
    pytest.param("Lumen & Orrin - Cloudy Harbour (Orrin Remix)",
                 _hit("a", "Lumen", "Cloudy Harbour", version="Orrin Remix"), id="remixer-in-row"),
    pytest.param("Lumen - Cloudy Harbour (Orrin Remix)",
                 _hit("a", "Lumen", "Cloudy Harbour (Orrin Remix)", artists=("Lumen", "Orrin")),
                 id="remixer-in-catalogue"),
    pytest.param("Vesper & Kalt - Pleasure Dome",
                 _hit("a", "Vesper, Kalt", "Pleasure Dome"), id="ampersand-against-comma"),
    pytest.param("Kalt and Vesper - Pleasure Dome",
                 _hit("a", "Vesper", "Pleasure Dome", artists=("Vesper", "Kalt")),
                 id="order-and-word-joiner"),
    pytest.param("Vesper x Kalt - Pleasure Dome",
                 _hit("a", "Vesper feat. Kalt", "Pleasure Dome"), id="x-against-feat"),
    pytest.param("Vesper & Kalt - Pleasure Dome",
                 _hit("a", "Vesper", "Pleasure Dome (feat. Kalt)"), id="feature-in-the-title"),
    pytest.param("Noe Arden - Deja vu", _hit("a", "Noé Ardén", "Déjà Vu"), id="case-and-accents"),
    pytest.param("Noe Arden - Deja vu (Original Mix)", _hit("a", "Noe Arden", "Deja vu"),
                 id="original-mix-is-no-version"),
    pytest.param("Noe Arden - Deja vu (Extended Version)",
                 _hit("a", "Noe Arden", "Deja vu", version="Extended Mix"),
                 id="extended-version-is-extended-mix"),
    pytest.param("Noe Arden - Deja vu - Radio Edit",
                 _hit("a", "Noe Arden", "Deja vu [Radio Edit]"), id="dash-against-square"),
    pytest.param("Noe Arden - Deja vu (Radio Edit)",
                 _hit("a", "Noe Arden", "Deja vu", version="Radio Edit"), id="round-against-field"),
]

#: The near pair of each, which must not match.
NEAR = [
    pytest.param("Lumen & Orrin - Cloudy Harbour (Pell Remix)",
                 _hit("a", "Lumen", "Cloudy Harbour", version="Pell Remix"),
                 id="a-remix-by-someone-not-in-the-row"),
    pytest.param("Lumen - Cloudy Harbour (Orrin Remix)",
                 _hit("a", "Lumen", "Cloudy Harbour", version="Pell Remix"), id="another-remixer"),
    pytest.param("Vesper & Kalt - Pleasure Dome",
                 _hit("a", "Vesper", "Pleasure Dome"), id="a-credit-the-catalogue-lacks"),
    pytest.param("Vesper & Kalt - Pleasure Dome",
                 _hit("a", "Vesper", "Pleasure Dome", artists=("Vesper", "Kalten")),
                 id="an-artist-sharing-name-parts"),
    pytest.param("Noe Arden - Deja vu (Edit)",
                 _hit("a", "Noe Arden", "Deja vu", version="Extended Mix"), id="edit-against-extended"),
    pytest.param("Noe Arden - Deja vu (Radio Edit)",
                 _hit("a", "Noe Arden", "Deja vu", version="Edit"), id="radio-edit-against-edit"),
    pytest.param("Noe Arden - Deja vu (Dub)", _hit("a", "Noe Arden", "Deja vu"), id="dub-against-none"),
    pytest.param("Noe Arden - Deja vu (Extended Mix)", _hit("a", "Noe Arden", "Deja vu"),
                 id="extended-against-none"),
    pytest.param("Noe Arden - Deja vu (Original Mix)",
                 _hit("a", "Noe Arden", "Deja vu", version="R.A. Mix"), id="original-against-a-mix"),
    pytest.param("Pell Ostra - Bounce Line (Tam's Freeze Mix)",
                 _hit("a", "Pell Ostra", "Bounce Line", version="Tam's Nu Freeze Mix"),
                 id="a-mix-name-one-word-longer"),
]


@pytest.mark.parametrize(("line", "hit"), MATCHING)
def test_each_rule_matches_its_pair_exactly(line, hit):
    assert _exact(line, hit) == [True]


@pytest.mark.parametrize(("line", "hit"), NEAR)
def test_the_near_pair_of_each_rule_does_not_match(line, hit):
    assert _exact(line, hit) == [False]


@pytest.mark.parametrize(("line", "hit"), MATCHING)
def test_the_matching_pair_has_one_normal_form(line, hit):
    track = match.read_row(hit, origin=match.TIDAL, position=1)
    named = [one["name"] for one in getattr(hit, "artists", ())]
    assert candidates.normal_form(track, named) in {
        candidates.normal_form(one) for one in _row(line).readings
    }


def test_a_matched_row_is_listed_only_as_the_one_exact_track():
    answer = candidates.read_answer(
        _row("Lumen & Orrin - Cloudy Harbour (Orrin Remix)"),
        (_hit("a", "Lumen", "Cloudy Harbour", version="Orrin Remix"),
         _hit("b", "Lumen", "Cloudy Harbour", version="Pell Remix")),
    )
    sole = candidates.sole_exact(answer)
    assert sole is not None and sole.track.ref == "a"


def test_two_entries_that_normalise_alike_under_two_ids_refuse():
    answer = candidates.read_answer(
        _row("Vesper & Kalt - Pleasure Dome"),
        (_hit("a", "Vesper, Kalt", "Pleasure Dome"), _hit("b", "Kalt & Vesper", "Pleasure Dome")),
    )
    assert [one.exact for one in answer.candidates] == [True, True]
    assert candidates.sole_exact(answer) is None


def test_a_one_word_dash_version_still_reads_two_ways_and_is_not_listed():
    answer = candidates.read_answer(
        _row("Noe Arden - Deja vu - Edit"), (_hit("a", "Noe Arden", "Deja vu", version="Edit"),)
    )
    assert answer.ambiguous and candidates.sole_exact(answer) is None


def test_a_title_of_brackets_alone_naming_a_version_is_still_refused():
    """R-1640: a row whose title is a version and nothing else stays unreadable."""
    with pytest.raises(match.UnreadableList):
        _row("Noe Arden - (Extended Mix)")


def test_a_remixer_who_is_the_only_artist_stays_the_artist():
    track = _row("Orrin - Cloudy Harbour (Orrin Remix)")
    assert candidates.normal_form(track).artists == frozenset({"orrin"})
    assert _exact("Lumen - Cloudy Harbour (Orrin Remix)",
                  _hit("a", "Orrin", "Cloudy Harbour", version="Orrin Remix")) == [False]


def test_a_joiner_inside_a_word_does_not_split_a_name():
    track = _row("Saxandra Loftin - Andante")
    assert candidates.normal_form(track).artists == frozenset({"saxandra loftin"})


def test_a_name_the_split_repeats_is_one_act_not_one_artist():
    """Round one: ``Dux & Dux`` is not the artist ``Dux``."""
    assert candidates.normal_form(_row("Dux & Dux - Crown Line")).artists == frozenset({"dux dux"})
    assert _exact("Dux & Dux - Crown Line", _hit("a", "Dux", "Crown Line")) == [False]


def test_a_mashup_credit_is_not_a_joined_credit():
    """Round one: ``vs`` joins nothing, as the brief does not name it."""
    assert _exact("Vesper vs Kalt - Pleasure Dome",
                  _hit("a", "Vesper, Kalt", "Pleasure Dome")) == [False]
