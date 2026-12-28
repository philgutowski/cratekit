"""U1214: a genre is refused with the taxonomy's own reason and the genres that work.

The words pure, over the shipped taxonomy and an edited copy; then each place the
one test refuses at, ``tag set``, ``tag suggest --set`` and a phone's batch; then
every command a string of the tagging package names, held to the parser.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from cratekit.core import active_taxonomy, taxonomy
from cratekit.core.cause import CratekitError
from cratekit.swipe import answers
from cratekit.swipe import cli as swipe_cli
from cratekit.tagging import genre_set, not_a_genre, suggest, suggest_cli
from tests.cli_drive import drive
from tests.test_docs_current import _parser_flags, verb_mentions
from tests.test_tag_rows import _field_policies as _field_policies  # noqa: PLC0414
from tests.test_tag_rows import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_tag_rows import _reader_cache as _reader_cache  # noqa: PLC0414
from tests.test_tag_rows import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_tag_rows import machine as machine  # noqa: PLC0414
from tests.test_tag_rows import silence as silence  # noqa: PLC0414

DECLARED = taxonomy.default_taxonomy()
TAGGING = Path(suggest.__file__).parent

#: The genres the shipped fallback folder is reached by, its coarse words left out.
CATCH_ALL = (
    "Acapella", "DJ Tools / Acapellas", "DJ Tools / Samples", "Electro",
    "Electro (Classic / Detroit / Modern)", "Experimental", "Live Electronic",
    "Loop Samples", "Mainstage",
)
NON_ELECTRONIC = (
    "Afrobeat", "Alternative", "Bollywood", "Caribbean", "Classical", "Contemporary Classical",
    "Country", "Folk", "Funk", "Indie Rock", "Latin", "NonElectronic / Pop", "Punk", "Rock",
    "Tango", "World Music",
)

COARSE = "too coarse to be a final genre"
GUESSED = "filed by no exact declaration"
NO_ROW = "no row of its own in that bucket's sub_by_source map"

#: Each refused word of the brief: the taxonomy's reason, and the genres offered first.
REFUSED = {
    "too-coarse": ("Electronica", COARSE, CATCH_ALL),
    "the-fallback-folder": ("Electronica / Other", COARSE, CATCH_ALL),
    "a-keyword-only": ("Zydeco House", GUESSED, ()),
    "no-row-of-its-own": ("NonElectronic", NO_ROW, NON_ELECTRONIC),
    "nobody-declares": ("Zydeco", GUESSED, ()),
}
CASES = pytest.mark.parametrize(("word", "reason", "near"), REFUSED.values(), ids=REFUSED)


# 1. The words


@CASES
def test_a_refused_word_carries_the_taxonomys_reason_and_the_genres_near_it(word, reason, near):
    refused = not_a_genre.why_not(DECLARED, f" {word} ")
    assert reason in refused.detail["reason"]
    assert refused.sentence.startswith(f"{word!r} is not a genre the active taxonomy declares")
    assert refused.sentence.endswith(refused.detail["reason"])
    assert refused.detail["genre"] == word
    assert tuple(refused.detail["offered"]) == near
    assert len(refused.steps) == (2 if near else 1)
    assert all(repr(genre) in refused.steps[0] for genre in near)
    said = " ".join(refused.steps)
    assert sorted(said.count(f": {genre!r}") + said.count(f", {genre!r}") for genre in refused.detail["usable"]) == (
        [1] * len(refused.detail["usable"])
    ), "each usable genre is listed once"
    assert "crate " not in said


def test_every_genre_named_is_accepted_and_no_accepted_genre_is_left_out():
    named = not_a_genre.usable(DECLARED)
    assert all(suggest.suggestable(DECLARED, genre) for genre in named)
    written = {word for bucket in DECLARED.buckets for word in (bucket.display, *bucket.aliases)}
    assert set(named) == {word for word in written if suggest.suggestable(DECLARED, word)}
    assert len(named) > 70


@pytest.mark.parametrize(("word", "near"), [
    ("deep house", ("Deep House",)),
    ("trap", ("Trap / Future Bass", "Trap / Wave")),
    ("rominimal", ("Rominimal", "Minimal / Deep Tech")),
    ("electronica_other", CATCH_ALL),
    ("", ()),
], ids=["another-case", "written-under-it", "another-case-of-an-alias", "a-folders-id", "blank"])
def test_the_nearest_genres_come_first(word, near):
    assert tuple(not_a_genre.why_not(DECLARED, word).detail["offered"]) == near


def test_a_style_sub_and_a_genre_sub_offer_the_words_that_file_into_them():
    text = taxonomy.shipped_template_text("default")
    edited = text.replace('id = "pop"\ndisplay = "Pop"', 'id = "pop"\ndisplay = "Chart"', 1)
    edited = edited.replace('display = "Rominimal"\n', 'display = "Romanian"\n', 1)
    assert edited.count('"Chart"') == edited.count('"Romanian"') == 1
    declared = taxonomy.load_taxonomy(edited)
    assert not_a_genre.why_not(declared, "Chart").detail["offered"] == ["NonElectronic / Pop"]
    assert not_a_genre.why_not(declared, "Romanian").detail["offered"] == ["Rominimal"]


def test_a_genre_subs_source_that_is_itself_too_coarse_is_not_offered():
    text = taxonomy.shipped_template_text("default")
    edited = text.replace('display = "Rominimal"\n', 'display = "Romanian"\n', 1)
    edited = edited.replace("too_coarse_as_source = [", 'too_coarse_as_source = [\n  "Rominimal",', 1)
    refused = not_a_genre.why_not(taxonomy.load_taxonomy(edited), "Romanian")
    assert refused.detail["offered"] == []
    assert "'Rominimal'" not in " ".join(refused.steps)


def test_the_reason_is_empty_exactly_where_a_folder_is_named():
    for word in (*not_a_genre.usable(DECLARED), *(one[0] for one in REFUSED.values()), ""):
        assert bool(DECLARED.folder_problem(word)) is (DECLARED.named_folder(word) is None), word


# 2. The three places one test refuses at


def _batch(value: str) -> str:
    return json.dumps({"version": answers.BATCH_VERSION, "answers": [{
        "phone": "phone-a", "id": "a1", "content_id": "10", "location": "/music/a.flac",
        "kind": "genre", "value": value, "phone_time": "2026-12-01T10:00:00.000Z",
    }]})


@CASES
def test_the_three_places_refuse_in_the_same_words(word, reason, near, monkeypatch):
    monkeypatch.setattr(active_taxonomy, "load", lambda _cfg: DECLARED)
    text = _batch(word)
    refusals = {}
    for place, asked in {
        "set": lambda: genre_set.assert_declared(DECLARED, word),
        "suggest": lambda: suggest_cli.picks([f"10={word}"], DECLARED),
        "phone": lambda: answers.parse_batch(
            text, swipe_cli._is_genre(None, text), swipe_cli._why_not(None)
        ),
    }.items():
        with pytest.raises(CratekitError) as refused:
            asked()
        refusals[place] = refused.value.cause
    said = not_a_genre.why_not(DECLARED, word)
    for place, cause in refusals.items():
        assert said.sentence in cause.message, place
        assert reason in cause.message, place
        assert tuple(cause.remediation.steps)[: len(said.steps)] == said.steps, place
        assert {key: cause.detail[key] for key in said.detail} == said.detail, place
    assert refusals["suggest"].detail["set"] == f"10={word}"
    assert refusals["phone"].detail["answer"] == 0
    assert refusals["phone"].reason == "swipe-batch-invalid"


@pytest.mark.parametrize("word", ["Deep House", "Electro", "NonElectronic / Pop", "Rominimal"])
def test_a_declared_genre_is_accepted_as_before(word, monkeypatch):
    monkeypatch.setattr(active_taxonomy, "load", lambda _cfg: DECLARED)
    assert genre_set.assert_declared(DECLARED, f" {word} ") == word
    assert suggest_cli.picks([f"10={word}"], DECLARED) == {"10": word}
    text = _batch(word)
    (answer,) = answers.parse_batch(text, swipe_cli._is_genre(None, text), swipe_cli._why_not(None))
    assert answer.value == word


@pytest.mark.parametrize("verb", [
    ["tag", "set", "Electronica", "--row", "10"], ["tag", "suggest", "--set", "10=Electronica"],
], ids=["set", "suggest"])
def test_the_verb_prints_the_reason_and_the_genres(machine, silence, verb):
    _code, refused = drive(verb)
    cause = refused["cause"]
    assert cause["reason"] == "review-selection-invalid"
    assert COARSE in cause["message"] and COARSE in cause["detail"]["reason"]
    assert tuple(cause["detail"]["offered"]) == CATCH_ALL
    assert "Deep House" in cause["detail"]["usable"]


def test_swipe_record_refuses_with_the_reason_and_the_genres(machine, silence, tmp_path):
    sent = tmp_path / "batch.json"
    sent.write_text(_batch("Electronica"), encoding="utf-8")
    _code, refused = drive(["swipe", "record", str(sent)])
    cause = refused["cause"]
    assert cause["reason"] == "swipe-batch-invalid"
    assert COARSE in cause["message"]
    assert tuple(cause["detail"]["offered"]) == CATCH_ALL


# 3. The commands the package names


def _strings(source: str) -> list[str]:
    """Every string a module builds, its docstrings left out and each f string's holes blank."""
    tree = ast.parse(source)
    skipped: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            skipped.add(id(node.value))
        if isinstance(node, ast.JoinedStr):
            skipped.update(id(part) for part in node.values)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            found.append("".join(
                part.value if isinstance(part, ast.Constant) else "{}" for part in node.values
            ))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skipped:
            found.append(node.value)
    return found


def _commands(source: str, verbs) -> tuple[set[str], list[str]]:
    # The leading mark keeps a string's first word from being read as a verb of its own.
    named, unknown, _flags = verb_mentions([(0, f"> {text}") for text in _strings(source)], verbs)
    return named, unknown


def test_every_command_a_tagging_string_names_is_one_the_registry_holds():
    verbs = _parser_flags()
    named: set[str] = set()
    for path in sorted(TAGGING.rglob("*.py")):
        found, unknown = _commands(path.read_text(encoding="utf-8"), verbs)
        assert not unknown, f"{path.name} names a command that does not exist: {unknown}"
        named |= found
    assert {"adopt move", "report genres", "tag rows"} <= named


def test_the_guard_reads_a_command_split_over_two_strings_and_one_inside_an_f_string():
    verbs = {"taxonomy alias": None, "tag set": None}
    source = 'a = ("`crate taxonomy "\n     "show` lists them")\nb = f"{a}: run crate tag sets"\n'
    named, unknown = _commands(source, verbs)
    assert (named, len(unknown)) == (set(), 2)
    assert _commands('"""crate taxonomy show"""\na = "run `crate tag set`"', verbs) == ({"tag set"}, [])
