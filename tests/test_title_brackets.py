"""U1200: a bracket group is read to its own matching bracket, brackets inside it and all."""

from __future__ import annotations

import itertools
import re
from urllib.parse import parse_qs, urlsplit

import pytest

from cratekit.acquire import brackets, match, match_identity
from cratekit.tagging import discogs, searchers
from tests._containers import tagged_container
from tests.test_discogs_searcher import discogs_answer, release, results, routed, searcher
from tests.test_match_states import resolve

#: The card's shape under made up names.
MIX = "Orla (Sund) Remix"
NESTED = f"Tide Line ({MIX})"

#: The patterns as they stood before U1200, the reading every other title keeps.
_FLAT = re.compile(r"\s*[(\[]([^()\[\]]*)[)\]]\s*$")
_FLAT_ANYWHERE = re.compile(r"[(\[]([^()\[\]]*)[)\]]")
_FLAT_ROUND = re.compile(r"\s*\([^()]*\)\s*$")


def split_before(title: str) -> tuple[str, str]:
    """``split_version`` as it stood before U1200."""
    remaining = title.strip()
    kept: list[str] = []
    while (found := _FLAT.search(remaining)) is not None:
        inside = found.group(1).strip()
        if found.start() == 0 and not match_identity._names_a_version(inside):
            remaining = inside
            break
        remaining = remaining[: found.start()].strip()
        if inside and not match_identity._is_a_credit(inside):
            kept.append(inside)
    return remaining, " ".join(reversed(kept))


def newly_read(title: str, marks: str = "()[]") -> bool:
    """Whether every bracket cancels against its own kind and one group holds another."""
    left = "".join(c for c in title if c in marks)
    if not re.search(r"[(\[][(\[]", left):
        return False
    while (less := left.replace("()", "").replace("[]", "")) != left:
        left = less
    return not left


def wanted(title: str, version: str = "", isrc: str | None = None) -> match.Wanted:
    return match.read_row(
        {"artist": "Aurora Bloom", "title": title, "version": version, "isrc": isrc},
        origin=match.TIDAL, position=1)


@pytest.fixture
def held(tmp_path):
    """An index of files by Aurora Bloom under the titles given, each with an ISRC if named."""
    def index(*titles: str, isrc: str | None = None) -> match.LibraryIndex:
        more = {"isrc": isrc} if isrc else {}
        return match.index_paths([
            tagged_container(tmp_path, tmp_path / "library" / f"{number}.flac",
                             artist="Aurora Bloom", title=title, **more)
            for number, title in enumerate(titles)
        ])
    return index


# The split


@pytest.mark.parametrize(
    ("spelled", "expected"),
    [
        (NESTED, ("Tide Line", MIX)),
        (f"Tide Line [{MIX}]  ", ("Tide Line", MIX)),
        ("Tide Line (Orla [Sund] Remix)", ("Tide Line", "Orla [Sund] Remix")),
        ("Tide Line [Orla (Sund) Remix]", ("Tide Line", MIX)),
        ("Tide Line (Orla (Sund (North)) Remix)", ("Tide Line", "Orla (Sund (North)) Remix")),
        ("Tide Line (Remix (Sund))", ("Tide Line", "Remix (Sund)")),
        # A credit beside a nested mix, and a credit that is nested itself.
        (f"{NESTED} (feat. Mira)", ("Tide Line", MIX)),
        (f"Tide Line (feat. Mira) ({MIX})", ("Tide Line", MIX)),
        ("Tide Line (feat. Mira (Sund))", ("Tide Line", "")),
        ("Tide Line (feat. Mira (Sund)) (Radio Edit)", ("Tide Line", "Radio Edit")),
        (f"{NESTED} (Radio Edit)", ("Tide Line", f"{MIX} Radio Edit")),
        # A dash version keeps reading past a nested group.
        (f"Tide Line - Nightwave Remix ({MIX})", ("Tide Line", f"Nightwave Remix {MIX}")),
        ("(Tide (Line))", ("Tide (Line)", "")),
        # Reading the nested group would leave no title, so the walk stops before it, as it did.
        (f"({MIX})", (f"({MIX})", "")),
        (f"({MIX}) (Live)", (f"({MIX})", "Live")),
        (f"(Live) ({MIX})", (f"(Live) ({MIX})", "")),
        ("(Interlude) (feat. Mira (Sund))", ("(Interlude) (feat. Mira (Sund))", "")),
        (f"() ({MIX}) (Live)", (f"() ({MIX})", "Live")),
        ("((Tide Line))", ("(Tide Line)", "")),
    ],
)
def test_a_nested_group_is_read_to_its_own_bracket(spelled, expected):
    assert match.split_title(spelled) == expected


@pytest.mark.parametrize(
    ("spelled", "version"),
    [
        ("Tide Line (feat. Mira (Nightwave Remix))", "feat. Mira (Nightwave Remix)"),
        ("Tide Line (feat. Mira (Live at the Pier))", "feat. Mira (Live at the Pier)"),
        ("Tide Line (feat. Mira [Remastered 2011])", "feat. Mira [Remastered 2011]"),
        ("Tide Line (feat. Mira (Sund) Nightwave Remix)", "feat. Mira (Sund) Nightwave Remix"),
        ("Tide Line ((feat. Mira) Nightwave)", "(feat. Mira) Nightwave"),
    ],
)
def test_a_group_that_holds_a_credit_and_a_mix_is_never_matched_to_the_plain_record(
        held, spelled, version):
    """Dropped as a credit it would lose the mix, and the plain file would be read as it."""
    assert match.split_title(spelled) == ("Tide Line", version)
    (found,) = resolve([wanted(spelled)], held("Tide Line")).matches
    assert found.state is match.MatchState.NEEDS_REVIEW


@pytest.mark.parametrize(
    "spelled",
    [
        "Tide Line (Orla (Sund) Remix", "Tide Line Orla (Sund) Remix)", "Tide Line (Orla (Sund Remix)",
        "Tide Line (Orla Sund) Remix)", "Tide Line (Orla [Sund) Remix]", "Tide Line (Orla (Sund] Remix)",
        f"Smile :) {NESTED}", f"Tide ( Line ({MIX})", f"{NESTED} (Live]", f"{NESTED} (Live",
        "Tide Line (Live]", "Tide Line ) (Live)",
    ],
)
def test_a_title_whose_brackets_do_not_balance_reads_as_before(spelled):
    assert not newly_read(spelled)
    assert match.split_version(spelled) == split_before(spelled)


def test_every_title_with_no_nested_group_splits_as_before():
    """Every string of these pieces up to five long, so no shape is left to a list."""
    pieces = ("a", " ", "(", ")", "[", "]", "feat x", "mix")
    read = 0
    for size in range(1, 6):
        for made in itertools.product(pieces, repeat=size):
            title = "".join(made)
            if newly_read(title):
                read += 1
                assert match.split_version(title)[0] or not split_before(title)[0], title
                continue
            assert match.split_version(title) == split_before(title), title
            assert brackets.every_group(title) == tuple(_FLAT_ANYWHERE.findall(title)), title
    assert read > 50, "the sweep met no nested title, so it could not tell the two apart"


@pytest.mark.parametrize(
    "title",
    [
        "Tide Line", "Tide Line (Extended Mix)", "Tide Line [Radio Edit]", "(Not Just) Tide Line (Part 1)",
        "[Premade Sandwiches] (Live)", "Tide Line (feat. Mira) (Someone Remix)", "(Extended)", "[]",
        "Tide Line - Nightwave Remix (Radio Edit)", "Tide - Line", "(Without You Remix)", "❤ (Live)",
    ],
)
def test_an_ordinary_title_splits_as_before(title):
    assert match.split_version(title) == split_before(title)


# The match


@pytest.mark.parametrize("isrc", ["QZABC2400001", None])
def test_a_file_named_with_the_nested_mix_is_the_accounts_row(held, isrc):
    """By ISRC and title where both carry one, and by title and version where neither does."""
    (found,) = resolve([wanted("Tide Line", MIX, isrc)], held(NESTED, isrc=isrc)).matches
    assert found.state is match.MatchState.MATCHED
    assert found.why is (match.Why.ISRC_EXACT if isrc else match.Why.EXACT)


@pytest.mark.parametrize("title", ["Tide Line", "Tide Line (Orla Remix)"])
def test_a_nested_mix_is_never_matched_to_another_version(held, title):
    (found,) = resolve([wanted("Tide Line", MIX)], held(title)).matches
    assert found.state is match.MatchState.NEEDS_REVIEW


# What is already stored


def test_a_suppression_recorded_under_the_spelled_title_is_still_found():
    recorded = match.version_identity(artist="Aurora Bloom", title=NESTED)
    for row in (wanted(NESTED), wanted("Tide Line", MIX)):
        assert recorded in row.suppression_spellings


def test_one_question_is_asked_however_the_row_carries_its_nested_mix():
    apart = wanted("Tide Line", MIX).question(match.Why.VERSION_DIFFERS)
    assert (apart["recording"], apart["version"]) == (
        match.recording_identity("Aurora Bloom", "Tide Line"), match.version_token(MIX))
    assert wanted(NESTED).question(match.Why.VERSION_DIFFERS) == apart


@pytest.mark.parametrize(
    "spelled",
    [
        "Tide Line (feat. Mira (Sund)) (Nightwave Mix) (Radio Edit)",
        "Tide Line (feat. Mira (Sund)) - Nightwave Remix",
        "Tide Line (feat. Mira (Sund))",
    ],
)
def test_a_nested_credit_stays_in_every_address_a_row_is_suppressed_under(spelled):
    """Else deleting the plain record would withhold the one the guest is on."""
    row = wanted(spelled)
    assert all("feat. mira (sund)" in one["title"] for one in row.suppression_spellings)
    assert row.uncredited_spellings == ()


# The Discogs question


@pytest.mark.parametrize(
    ("track", "asked"),
    [
        (NESTED, "Tide Line"),
        ("Tide Line (Orla (Sund (North)) Remix)", "Tide Line"),
        ("(Tide (Line))", "(Tide (Line))"),
        # As before: the round group alone, once, whatever square brackets it holds.
        ("Tide Line (Live) (Extended Mix)", "Tide Line (Live)"),
        (f"Tide Line [{MIX}]", f"Tide Line [{MIX}]"),
        ("Tide Line (Orla [Sund) Mix", "Tide Line (Orla [Sund) Mix"),
        ("Tide Line (Orla [Sund)", "Tide Line"),
        ("Tide Line (Orla (Sund)", "Tide Line (Orla"),
        ("] (Tide (Sund))", "] (Tide (Sund))"),
        ("Tide Line Orla (Sund) Remix)", "Tide Line Orla (Sund) Remix)"),
    ],
)
def test_the_discogs_question_leaves_out_the_whole_last_group(track, asked):
    seen: list[str] = []
    fetch = routed(search=results(31), releases={31: release(31)}, seen=seen)
    discogs_answer(searcher(fetch)("Aurora Bloom", track))
    (url,) = [one for one in seen if one.startswith(searchers.DISCOGS_SEARCH)]
    assert parse_qs(urlsplit(url).query)["track"] == [asked]


def test_the_discogs_strip_is_as_before_for_every_title_with_no_nested_group():
    for size in range(1, 7):
        for made in itertools.product("a ()[]", repeat=size):
            title = "".join(made)
            if not newly_read(title):
                assert discogs._last_group_stripped(title) == _FLAT_ROUND.sub("", title).strip(), title
