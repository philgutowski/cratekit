"""U1128: a set named from its page drops symbols and emoji from the playlist name.

The page's title and uploader are cleaned before they name the set; a word a
person typed with ``--dj`` or ``--set-name`` is used exactly as given. Every
name here is made up.
"""

from __future__ import annotations

import pytest

from cratekit.cli.output import digest_of
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.export.set_common import plain_words
from cratekit.intake import fetch, set_playlist
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.intake.test_set_fetch import URL, PageWritingFetcher
from tests.intake.test_workers import three_tracks
from tests.test_u129_set_account_playlist import ACCOUNT_GATE
from tests.test_u129_set_account_playlist import account as account  # noqa: PLC0414
from tests.test_u129_set_account_playlist import cfg as cfg  # noqa: PLC0414
from tests.test_u129_set_account_playlist import installed as installed  # noqa: PLC0414
from tests.test_u129_set_account_playlist import recognised as recognised  # noqa: PLC0414

#: A title in the shape the card was filed from, with a hieroglyph in it.
GLYPH_TITLE = "9_06_12 LANTERN HOUSE LH \U0001315b mix 6 - Ivo Marrow - (Night Radio 2012) sep 12"
GLYPH_CLEAN = "9_06_12 LANTERN HOUSE LH mix 6 - Ivo Marrow - (Night Radio 2012) sep 12"


def _page(title: str, uploader: str = "Lantern House") -> dict:
    return {"title": title, "uploader": uploader, "upload_date": "20120906"}


def _words(page: dict, **flags) -> set_playlist.SetWords:
    return set_playlist.words_from_page(page, **flags)


def test_the_hieroglyph_title_loses_the_glyph_and_keeps_every_word():
    assert _words(_page(GLYPH_TITLE)).name == GLYPH_CLEAN


def test_an_emoji_between_two_words_leaves_one_space():
    assert _words(_page("Sunrise \U0001f3a7 Session")).name == "Sunrise Session"
    assert plain_words("Deep\u2500\u2500Cuts \U0001f525\U0001f525 Live") == "Deep Cuts Live"
    assert _words(_page("Night\u2728Drive\U0001f3a7Session")).name == "Night Drive Session"
    assert plain_words("x\U0001315by") == "x y"


def test_every_space_and_line_break_reads_as_one_space():
    assert plain_words("Live\u00a0at\u3000Harbour\nHall\tB\u2028C") == "Live at Harbour Hall B C"


@pytest.mark.parametrize(
    "word",
    [
        "Tom\u00e1s Ferreira",
        "Toma\u0301s Ferreira",  # a decomposed accent rides on its letter
        "\u00d8stby",
        "\u041d\u043e\u0447\u043d\u043e\u0439 \u0441\u0435\u0442",
        "\u6771\u4eac \u30df\u30c3\u30af\u30b9",
        "A+B $5 | c~d & e_f (g) [h] #2: 'i' \"j\"",
        "Ivo Marrow \u00d7 Lantern House",  # a math sign, a collaboration
        "Night in C\u266f \u20ac5",
    ],
)
def test_letters_in_any_script_and_ascii_punctuation_are_kept(word):
    assert plain_words(word) == word
    assert _words(_page(word, uploader="Nobody")).name == word


def test_the_uploader_is_cleaned_as_the_dj_word():
    words = _words(_page("Night Drive", uploader="\u2726 Lantern House \u2726"))
    assert words.dj == "Lantern House"


def test_the_uploader_is_taken_off_the_front_after_both_are_cleaned():
    page = _page("\U0001f30a Lantern House - Night Drive", uploader="Lantern House \U0001f30a")
    assert _words(page).name == "Night Drive"


def test_a_flag_word_is_used_exactly_as_typed():
    typed = _words(_page(GLYPH_TITLE), dj="Ivo \u2726 Marrow", set_name="Night \U0001f3a7 Radio")
    assert (typed.dj, typed.name) == ("Ivo \u2726 Marrow", "Night \U0001f3a7 Radio")


def test_a_mark_left_by_a_dropped_emoji_goes_with_it():
    # A keycap and a variation selector ride on a digit and a dropped pictograph.
    assert plain_words("1\ufe0f\u20e3 Mix \u2764\ufe0f Tape a\u200db") == "1 Mix Tape ab"


def test_a_title_of_emoji_alone_reads_as_no_title_and_asks_for_set_name():
    with pytest.raises(CratekitError) as caught:
        _words(_page("\U0001f3a7\U0001f525 \u2728", uploader="Lantern House"))
    cause = caught.value.cause
    assert cause.reason == set_playlist.UNNAMED
    assert cause.detail["missing"] == ["--set-name"]
    assert "--set-name" in cause.message


def test_an_uploader_of_symbols_alone_asks_for_dj():
    with pytest.raises(CratekitError) as caught:
        _words(_page("Night Drive", uploader="\u2726\u2726"))
    assert caught.value.cause.detail["missing"] == ["--dj"]


def _gate(monkeypatch, recognised) -> dict:
    three_tracks(recognised)
    monkeypatch.setattr(fetch, "fetcher", lambda: PageWritingFetcher(_page(GLYPH_TITLE)))
    refused = exited(drive(["intake", "set", URL]), ExitCode.DECISION_REQUIRED)
    detail = refused["cause"]["detail"]
    assert detail["gate"] == ACCOUNT_GATE
    return detail


def test_the_gate_shows_the_clean_name_and_its_digest_is_stable(
    account,
    recognised,
    monkeypatch,
):
    first, second = _gate(monkeypatch, recognised), _gate(monkeypatch, recognised)
    assert "\U0001315b" not in repr(first)
    (item,) = first["shown"]["items"]
    assert item["name"] == f"9_06_12 Lantern House {GLYPH_CLEAN} sep 12"
    assert first["shown"]["playlist"].startswith(f"{item['name']}: ")
    assert first["shown"]["digest"] == second["shown"]["digest"]
    assert first["shown"]["digest"] == digest_of(
        {"kind": "intake-set-account", "name": item["name"]}
    )
