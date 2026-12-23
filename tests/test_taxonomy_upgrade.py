"""U132: what the shipped template declares that a library's copy lacks, and the copy with it added.

Each copy is cut with plain string operations, never the planner's own cut.
"""

from __future__ import annotations

import tomllib

import pytest

from cratekit.cli.verbs import taxonomy as upgrade_cli
from cratekit.core import active_taxonomy, config, routing, taxonomy
from cratekit.core import taxonomy_upgrade as upgrade
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import ExitCode
from tests.cli_drive import drive
from tests.test_active_taxonomy import write_active
from tests.test_config import valid_data
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414


def _shipped() -> str:
    return taxonomy.shipped_template_text(taxonomy.DEFAULT_TEMPLATE_NAME)


def _without(text: str, first: str, until: str) -> str:
    """``text`` with the span from ``first`` up to, not including, ``until`` taken out."""
    assert text.count(first) == 1, first
    head, _, tail = text.partition(first)
    assert tail.count(until) >= 1, until
    _, _, rest = tail.partition(until)
    return head + until + rest


FAVORITES_START = '[[sub_class]]\nid = "favorites"'
FAVORITES_END = "# The set-builder's family vocabulary"
SOUL_START = '[[bucket]]\nid = "soul"'
SOUL_END = "# HIP-HOP AT THE TOP LEVEL"
HIP_HOP_START = '[[bucket]]\nid = "hip_hop"'
HIP_HOP_END = "# JAZZ AT THE TOP LEVEL"


def _version(text: str, version: int) -> str:
    shipped = taxonomy.load_taxonomy(_shipped()).schema_version
    line = f"schema_version = {shipped}\n"
    assert text.count(line) == 1
    return text.replace(line, f"schema_version = {version}\n")


def _retag(text: str, word: str, was: str, now: str) -> str:
    """One vocabulary row's tag changed, as a copy made before a bucket shipped has it."""
    old = f'{{ word = "{word}", tag = "{was}" }}'
    assert text.count(old) == 1, old
    return text.replace(old, f'{{ word = "{word}", tag = "{now}" }}')


GENRE_SUB_START = "# A genre sub (U155)"
GENRE_SUB_END = "[[bucket]]\nid = \"house_funky_disco\""
ROMINIMAL_ALIAS = '  "Minimal / Deep Tech",\n  "Rominimal",\n'


def before_genre_subs(text: str) -> str:
    """``text`` as a copy made before U155 has it: no Rominimal alias and no genre sub."""
    assert text.count(ROMINIMAL_ALIAS) == 1
    text = text.replace(ROMINIMAL_ALIAS, '  "Minimal / Deep Tech",\n')
    return _without(text, GENRE_SUB_START, GENRE_SUB_END)


PEAK_START = "# THE PEAK BAND (U1125)"
PEAK_END = "# Two policies, not one 'excluded' flag."


def before_peak(text: str) -> str:
    """``text`` as a copy made before U1125 has it: no ``[energy.peak]`` table."""
    cut = _without(text, PEAK_START, PEAK_END)
    assert "peak" not in tomllib.loads(cut)["energy"]
    return cut


def behind() -> str:
    """A version 2 copy before Favorites, Soul, Rominimal (U155) and the Peak band (U1125),
    tagging soul as R&B."""
    text = _without(before_peak(before_genre_subs(_shipped())), FAVORITES_START, FAVORITES_END)
    text = _without(text, SOUL_START, SOUL_END)
    text = _swap(text, _row("Neo Soul"), "")  # a row U1208 leaves out of a copy with no Soul folder
    return _version(_retag(text, "Soul & Funk", "Soul", "R&B"), 2)


def live_shaped() -> str:
    """``behind`` with R&B still filing Soul's words, as the live library's copy does."""
    text = behind()
    old = 'aliases = [\n  "MPB",\n  "R&B",\n]\ntag_aliases = [\n  "rnb",\n]'
    assert text.count(old) == 1
    return text.replace(
        old,
        'aliases = [\n  "MPB",\n  "R&B",\n  "Soul",\n  "Soul / R&B",\n]\n'
        'tag_aliases = [\n  "rnb",\n  "soul & funk",\n]',
    )


def _bucket(text: str, bucket_id: str) -> taxonomy.Bucket:
    (found,) = [b for b in taxonomy.load_taxonomy(text).buckets if b.id == bucket_id]
    return found


def _plan(text: str) -> upgrade.Plan:
    return upgrade.plan(text, _shipped(), template=taxonomy.DEFAULT_TEMPLATE_NAME)


# The brief's four scenarios.


def _subsequence(short: list[str], long: list[str]) -> bool:
    remaining = iter(long)
    return all(any(line == other for other in remaining) for line in short)


def test_a_version_2_copy_gains_favorites_and_soul_in_place_and_keeps_every_line():
    """Declared order is behaviour: menus list it and a tie goes to the first declared."""
    copy = behind()
    assert taxonomy.load_taxonomy(copy).schema_version == 2
    found = _plan(copy)
    assert (found.from_version, found.to_version, found.shipped_version) == (2, 6, 6)
    assert found.classes == ("favorites",)
    assert found.buckets == ("soul",)
    assert found.tables == ("energy.peak",)
    assert found.held == ()
    after = taxonomy.load_taxonomy(found.after)
    assert after.schema_version == 6
    assert [c.id for c in after.sub_classes if c.signal == taxonomy.SIGNAL_PLAYLIST] == ["favorites"]
    shipped = taxonomy.load_taxonomy(_shipped())
    assert _bucket(found.after, "soul") == _bucket(_shipped(), "soul")
    (fav,) = [c for c in after.sub_classes if c.id == "favorites"]
    assert fav == [c for c in shipped.sub_classes if c.id == "favorites"][0]
    # Every line and entry the copy held is kept, in its order.
    raised = copy.replace("schema_version = 2\n", "schema_version = 6\n", 1)
    assert _subsequence(raised.splitlines(), found.after.splitlines())
    by_id = {b.id: b for b in after.buckets}
    for bucket in taxonomy.load_taxonomy(copy).buckets:
        assert by_id[bucket.id] == bucket
    # Soul arrived in this run, so the one later Discogs row that waited on it did too (U1208).
    assert found.rows == (("discogs", "Neo Soul"),)
    # One marker each for Favorites, Soul, the Peak band's table (U1125) and the row.
    assert found.after.count("# Added by crate taxonomy upgrade") == 4
    # An added entry sits where the shipped template puts it.
    assert [b.id for b in after.buckets] == [b.id for b in shipped.buckets]
    assert [c.id for c in after.sub_classes] == [c.id for c in shipped.sub_classes]
    # The added text parses back to the shipped entries.
    shipped_data, after_data = tomllib.loads(_shipped()), tomllib.loads(found.after)
    for kind, ids in (("sub_class", found.classes), ("bucket", found.buckets)):
        for entry_id in ids:
            (want,) = [e for e in shipped_data[kind] if e["id"] == entry_id]
            (got,) = [e for e in after_data[kind] if e["id"] == entry_id]
            assert got == want


def test_a_version_4_copy_with_every_entry_plans_nothing():
    found = _plan(_shipped())
    assert not found.writes
    assert not found.behind
    assert found.after == found.before
    assert (found.classes, found.buckets, found.held) == ((), (), ())
    assert found.keywords == ()


def test_an_edited_bucket_is_left_alone():
    copy = behind().replace('display = "R&B"', 'display = "R&B Edited By Hand"', 1)
    edited = _bucket(copy, "rnb")
    assert edited.display == "R&B Edited By Hand"
    found = _plan(copy)
    assert found.buckets == ("soul",)
    assert _bucket(found.after, "rnb") == edited


def test_a_rerun_plans_nothing():
    first = _plan(behind())
    assert first.writes
    again = _plan(first.after)
    assert not again.writes
    assert not again.behind
    assert again.after == first.after


# What the copy keeps.


def test_headers_that_cannot_be_matched_to_entries_put_the_block_at_the_end():
    """A quoted key leaves headers and entries uneven, so the block goes at the end."""
    text = behind()
    assert text.count("[[sub_class]]\n") > 1
    quoted = text.replace("[[sub_class]]\n", '[["sub_class"]]\n', 1)
    found = _plan(quoted)
    assert found.classes == ("favorites",)
    # Only the Peak band's table (U1125), appended after every entry, follows it.
    entries, _marker, table = found.after.rpartition("# Added by crate taxonomy upgrade")
    assert "[energy.peak]" in table and found.tables == ("energy.peak",)
    assert entries.rstrip("\n").endswith(
        upgrade.cut(_shipped(), upgrade.SUB_CLASS, "favorites").rstrip("\n")
    )
    before = [c.id for c in taxonomy.load_taxonomy(quoted).sub_classes]
    assert [c.id for c in taxonomy.load_taxonomy(found.after).sub_classes] == [
        *before,
        "favorites",
    ]


def test_a_placement_that_does_not_parse_is_not_kept_whole():
    """Inline entries cannot take a table at the end: a hold, not a ValueError."""
    assert upgrade._kept_whole("a = 1\n", "a = 1\nb = \n", upgrade.BUCKET, {}) is False


def test_a_shipped_template_that_does_not_load_is_not_the_copys_fault():
    broken = _shipped().replace('id = "rnb"', 'id = "R and B"', 1)
    with pytest.raises(ValueError) as caught:
        upgrade.plan(behind(), broken, template="default")
    assert not isinstance(caught.value, taxonomy.TaxonomyError)
    assert "shipped" in str(caught.value)


# What is held, and the hand edit it names.


def test_soul_is_held_while_rnb_still_files_its_words_until_the_hand_edit():
    copy = live_shaped()
    found = _plan(copy)
    assert found.classes == ("favorites",)
    assert found.buckets == ()
    (held,) = found.held
    assert (held.kind, held.id) == ("bucket", "soul")
    (reason,) = held.reasons
    assert "rnb" in reason
    for word in ("'Soul'", "'Soul / R&B'", "'soul & funk'"):
        assert word in reason
    assert _bucket(found.after, "rnb") == _bucket(copy, "rnb")
    assert found.missing_buckets == ("soul",)
    assert found.behind
    taxonomy.load_taxonomy(found.after)
    # The hand edit lets Soul in on the next run.
    by_hand = found.after.replace('  "Soul",\n  "Soul / R&B",\n', "", 1).replace(
        '  "soul & funk",\n', "", 1
    )
    again = _plan(by_hand)
    assert again.buckets == ("soul",)
    assert again.held == ()


JAZZ_START = "# JAZZ AT THE TOP LEVEL"
JAZZ_END = '[[bucket]]\nid = "non_electronic"'
#: The four lines a copy made before U133 files Jazz's words by, outside the bucket.
JAZZ_ALIAS = '  "Indie Rock",\n  "Jazz",\n  "Latin",'
JAZZ_SUB = '[[bucket.sub]]\nid = "jazz"\ndisplay = "Jazz"\ntag_aliases = [\n  "jazz",\n]\n\n'
JAZZ_MAP_ROW = '  { source = "Jazz", sub = "jazz" },\n'
JAZZ_VOCABULARY_ROW = '  { word = "Jazz", tag = "Jazz" },\n'


def _swap(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, old
    return text.replace(old, new)


def before_jazz() -> str:
    """The shipped text as it stood before U133: Jazz a style of NonElectronic."""
    text = _without(_shipped(), JAZZ_START, JAZZ_END)
    text = _swap(text, _row("Soul-Jazz"), "")  # U1208 leaves it out of a copy with no Jazz folder
    text = _swap(text, '  "Indie Rock",\n  "Latin",', JAZZ_ALIAS)
    text = _swap(text, '[[bucket.sub]]\nid = "classical"', JAZZ_SUB + '[[bucket.sub]]\nid = "classical"')
    text = _swap(
        text,
        '  { source = "Indie Rock", sub = "rock" },\n',
        '  { source = "Indie Rock", sub = "rock" },\n' + JAZZ_MAP_ROW,
    )
    return _swap(text, 'keyword = "jazz"\nbucket = "jazz"', 'keyword = "jazz"\nbucket = "non_electronic"')


def _without_jazz_words(text: str) -> str:
    """The three lines NonElectronic files Jazz by, taken out by hand."""
    text = _swap(text, JAZZ_ALIAS, '  "Indie Rock",\n  "Latin",')
    text = _swap(text, JAZZ_SUB, "")
    return _swap(text, JAZZ_MAP_ROW, "")


def test_jazz_is_held_while_non_electronic_still_files_its_words_and_every_place_is_named():
    """U133. The copy files Jazz three ways, and a vocabulary row writes it."""
    copy = before_jazz()
    assert _bucket(copy, "non_electronic").sub_by_source.map["Jazz"] == "jazz"
    found = _plan(copy)
    assert found.buckets == ()
    (held,) = found.held
    assert (held.kind, held.id) == ("bucket", "jazz")
    reasons = list(held.reasons)
    assert len(reasons) == 4, reasons
    alias, map_row, sub, row = reasons
    assert alias.startswith("the copy's bucket non_electronic already files 'Jazz'")
    assert map_row.startswith("the copy's bucket non_electronic, its source map row to jazz already files 'Jazz'")
    assert sub.startswith("the copy's bucket non_electronic, its sub jazz already files 'jazz'")
    assert row.startswith("the copy's [vocabulary.deezer] row 'Jazz' writes 'Jazz'")
    assert "take the row out with it" in row
    assert not found.writes
    assert found.missing_buckets == ("jazz",)
    # Held, the bucket is not added, so its keyword rule is not yet a difference.
    assert found.keywords == ()


def test_the_hand_edit_the_hold_names_lets_jazz_in_on_the_next_run():
    """The named lines out, the copy takes the bucket, and the keyword rule left is said."""
    by_hand = _without_jazz_words(before_jazz())
    by_hand = _swap(by_hand, JAZZ_VOCABULARY_ROW, "")
    found = _plan(by_hand)
    assert found.buckets == ("jazz",)
    assert found.held == ()
    assert _bucket(found.after, "jazz") == _bucket(_shipped(), "jazz")
    after = taxonomy.load_taxonomy(found.after)
    order = [b.id for b in after.buckets]
    assert order.index("hip_hop") + 1 == order.index("jazz") == order.index("non_electronic") - 1
    assert routing.resolve_bucket(after, "Jazz").bucket_id == "jazz"
    assert routing.suggest_tag(after, "Jazz", source="deezer").tag == "Jazz"
    assert routing.resolve_bucket(after, "Acid Jazz").bucket_id == "non_electronic"
    (sentence,) = found.keywords
    assert sentence.startswith("the shipped template's keyword rule 'jazz' sends a partial match")
    assert "the copy sends a partial match to non_electronic" in sentence
    assert "repoint it by hand" in sentence
    assert sentence in upgrade.remedy(found)


def test_a_copy_with_no_jazz_keyword_rule_is_told_it_has_none():
    by_hand = _swap(
        _without_jazz_words(before_jazz()).replace(JAZZ_VOCABULARY_ROW, "", 1),
        '[[fuzzy]]\nkeyword = "jazz"\nbucket = "non_electronic"\n\n',
        "",
    )
    (sentence,) = _plan(by_hand).keywords
    assert "the copy has no rule for it" in sentence


def test_one_place_filing_a_word_under_two_spellings_names_both_in_one_sentence():
    """An alias "Jazz" and a tag word "jazz" on one bucket are named in one sentence."""
    copy = _swap(before_jazz(), JAZZ_SUB, "")
    copy = _swap(copy, JAZZ_MAP_ROW, "")
    copy = _swap(copy, JAZZ_VOCABULARY_ROW, "")
    copy = _swap(
        copy,
        'rates = false\nenergy = { enabled = false }\n\n[[bucket.sub]]\nid = "classical"',
        'rates = false\ntag_aliases = [\n  "jazz",\n]\nenergy = { enabled = false }\n\n'
        '[[bucket.sub]]\nid = "classical"',
    )
    assert _bucket(copy, "non_electronic").tag_aliases == ("jazz",)
    (held,) = _plan(copy).held
    assert held.reasons == (
        "the copy's bucket non_electronic already files 'Jazz', 'jazz'; "
        "take those words out of it by hand",
    )


def test_a_copy_with_the_words_out_and_the_row_left_does_not_load():
    """Why the hold names the row: without it the hand edit refuses the copy."""
    by_hand = _without_jazz_words(before_jazz())
    with pytest.raises(taxonomy.TaxonomyError, match="vocabulary.deezer"):
        taxonomy.load_taxonomy(by_hand)


def test_every_bucket_of_the_copy_filing_a_word_is_named_not_the_first():
    """Two buckets filing "jazz" are two to edit, and the hold names both."""
    rnb = 'aliases = [\n  "MPB",\n  "R&B",\n]\ntag_aliases = [\n  "rnb",\n]'
    copy = _swap(before_jazz(), rnb, rnb.replace('  "rnb",', '  "jazz",\n  "rnb",'))
    assert "jazz" in _bucket(copy, "rnb").tag_aliases
    (held,) = _plan(copy).held
    named = [r for r in held.reasons if r.startswith("the copy's bucket ")]
    assert "the copy's bucket rnb already files 'jazz'; take that word out of it by hand" in named
    assert any(r.startswith("the copy's bucket non_electronic already files 'Jazz'") for r in named)


def test_a_vocabulary_row_whose_tag_files_where_the_template_shares_the_word_is_not_named():
    """Only the clashing bucket is named, not the row filing in the breaks bucket."""
    copy = _retag(_without(_shipped(), HIP_HOP_START, HIP_HOP_END), "Rap/Hip Hop", "Hip-Hop", "R&B")
    copy = _swap(copy, 'tag_aliases = [\n  "rnb",\n]', 'tag_aliases = [\n  "rnb",\n  "trap / wave",\n]')
    reggae = '  { word = "Reggae", tag = "Caribbean" },\n'
    copy = _swap(copy, reggae, reggae + '  { word = "Trap", tag = "Trap / Wave" },\n')
    (row,) = [w for v in taxonomy.load_taxonomy(copy).vocabularies for w in v.words if w.word == "Trap"]
    assert row.bucket == "breaks_dnb_dubstep"
    (held,) = _plan(copy).held
    assert held.reasons == (
        "the copy's bucket rnb already files 'trap / wave'; take that word out of it by hand",
    )


def test_a_word_the_shipped_template_files_twice_is_not_a_clash():
    """Trap / Wave routes to breaks and tags as Hip-Hop in the shipped template."""
    copy = _retag(_without(_shipped(), HIP_HOP_START, HIP_HOP_END), "Rap/Hip Hop", "Hip-Hop", "R&B")
    breaks = [b for b in taxonomy.load_taxonomy(copy).buckets if "Trap / Wave" in b.aliases]
    assert breaks, "the shipped breaks bucket no longer routes Trap / Wave"
    found = _plan(copy)
    assert found.buckets == ("hip_hop",)
    assert found.held == ()


def test_a_second_playlist_class_under_another_id_holds_favorites():
    copy = _shipped().replace('id = "favorites"', 'id = "my_favourites"', 1)
    found = _plan(copy)
    (held,) = found.held
    assert (held.kind, held.id) == ("sub_class", "favorites")
    assert any("only one is supported per signal" in r for r in held.reasons)
    assert not found.writes


def test_a_version_line_the_planner_cannot_find_holds_the_raise_and_what_needs_it():
    copy = behind().replace("schema_version = 2\n", '"schema_version" = 2\n', 1)
    assert taxonomy.load_taxonomy(copy).schema_version == 2
    found = _plan(copy)
    assert found.to_version == 2
    kinds = {(h.kind, h.id) for h in found.held}
    assert ("schema_version", "6") in kinds
    assert ("sub_class", "favorites") in kinds
    # The Peak band needs the version too (U1125), so it is held with it, by the loader's words.
    (peak,) = [h for h in found.held if (h.kind, h.id) == (upgrade.TABLE, "energy.peak")]
    assert any("write schema_version = 6" in reason for reason in peak.reasons)
    assert found.tables == () and "energy.peak" in found.missing_tables
    taxonomy.load_taxonomy(found.after)


def test_a_copy_that_does_not_load_is_refused_by_the_loader():
    with pytest.raises(taxonomy.TaxonomyError):
        _plan(behind().replace('id = "rnb"', 'id = "R and B"', 1))


# The cut.


def test_every_shipped_class_and_bucket_cuts_whole():
    data = tomllib.loads(_shipped())
    for kind in ("sub_class", "bucket"):
        for entry in data[kind]:
            text = upgrade.cut(_shipped(), kind, entry["id"])
            assert tomllib.loads(text)[kind] == [entry]


def test_a_cut_that_parses_to_something_else_refuses():
    reshaped = _shipped().replace(
        '[[bucket.split_from]]\nid = "rnb_low"', '[bucket_split]\nid = "rnb_low"', 1
    )
    with pytest.raises(ValueError):
        upgrade.cut(reshaped, "bucket", "soul")


# The words a person reads.


@pytest.mark.parametrize(
    ("say", "needles"),
    [
        (upgrade.gap, (
            "schema_version 2", "states 6", "favorites", "soul",
            "it lacks the Peak band [energy.peak]",
        )),
        (upgrade.remedy, (
            "crate taxonomy upgrade raises schema_version to 6 and adds favorites, "
            "the Peak band [energy.peak], never changing an entry the copy holds",
            "soul is held",
            "run crate taxonomy upgrade again",
        )),
    ],
    ids=["gap-names-both-versions-and-each-missing-entry", "remedy-names-the-verb-and-the-hand-edit"],
)
def test_the_words_a_person_reads(say, needles):
    words = say(_plan(live_shaped()))
    for needle in needles:
        assert needle in words


# The verb, through the real dispatcher.

VERB = ["taxonomy", "upgrade"]
APPLY = upgrade_cli.APPLY_GATE


@pytest.fixture
def configured(tmp_path, monkeypatch) -> config.Config:
    root = tmp_path / "library"
    root.mkdir()
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(root))
    cfg = config.from_dict(valid_data(root))
    config.save(cfg)
    config.reset_cache()
    return config.load()


def _backups(path) -> list:
    return sorted(p for p in path.parent.iterdir() if p.name.endswith(".bak"))


def _asked(argv: list[str] = VERB, gate: str = APPLY) -> tuple[str, dict]:
    """``argv`` refused at its explicit ``gate``: the run to answer, and the refusal."""
    code, refused = drive(argv)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    detail = refused["cause"]["detail"]
    assert detail["gate"] == gate and detail["explicit"] is True
    return refused["run_id"], refused


def _decided(run_id: str, option: str, gate: str = APPLY) -> None:
    code, envelope = drive(["run", "decide", run_id, gate, option, "--actor", "a-person"])
    assert code == int(ExitCode.OK), envelope


def _acted(run_id: str) -> dict:
    code, acted = drive(["--run", run_id, *VERB])
    assert code == int(ExitCode.OK), acted
    return acted


def _resumed(configured, text: str):
    """``text`` as the copy, asked and approved, ready for the verb to resume."""
    path = write_active(configured, text)
    run_id, _ = _asked()
    _decided(run_id, "approve")
    return path, run_id


def test_the_verb_asks_then_writes_the_upgraded_copy_and_keeps_the_old_one(configured):
    path = write_active(configured, behind())
    run_id, refused = _asked()
    shown = refused["cause"]["detail"]["shown"]
    changes = {(i["kind"], i["id"], i["change"]) for i in shown["items"]}
    assert changes == {
        ("schema_version", "6", "raise"),
        ("sub_class", "favorites", "add"),
        ("bucket", "soul", "add"),
        ("table", "energy.peak", "add"),
        ("vocabulary_row", "Neo Soul", "add"),
    }
    assert path.read_text(encoding="utf-8") == behind()
    _decided(run_id, "approve")
    acted = _acted(run_id)
    assert acted["data"]["digest"] == shown["digest"]
    assert [w["code"] for w in acted["warnings"]] == [upgrade_cli.UPGRADED]
    assert path.read_text(encoding="utf-8") == _plan(behind()).after
    (kept,) = _backups(path)
    assert kept.read_text(encoding="utf-8") == behind()
    assert str(kept) in acted["warnings"][0]["message"]


def test_a_second_run_plans_nothing_and_asks_nothing(configured):
    path = write_active(configured, _plan(behind()).after)
    code, acted = drive(VERB)
    assert code == int(ExitCode.OK) and acted["outcome"] == "no_op", acted
    assert [w["code"] for w in acted["warnings"]] == [upgrade_cli.NOTHING_TO_UPGRADE]
    assert _backups(path) == []


def test_what_is_held_is_said_and_written_around(configured):
    path, run_id = _resumed(configured, live_shaped())
    acted = _acted(run_id)
    codes = [w["code"] for w in acted["warnings"]]
    assert codes == [upgrade_cli.HELD, upgrade_cli.UPGRADED]
    assert "bucket soul" in acted["warnings"][0]["message"]
    assert "rnb" in acted["warnings"][0]["message"]
    after = path.read_text(encoding="utf-8")
    assert _bucket(after, "rnb") == _bucket(live_shaped(), "rnb")
    code, again = drive(VERB)
    assert again["outcome"] == "no_op"
    assert [w["code"] for w in again["warnings"]] == [upgrade_cli.HELD, upgrade_cli.NOTHING_TO_UPGRADE]


def test_the_upgrade_that_adds_jazz_says_the_copys_keyword_rule_is_left(configured):
    path, run_id = _resumed(configured, _swap(_without_jazz_words(before_jazz()), JAZZ_VOCABULARY_ROW, ""))
    acted = _acted(run_id)
    codes = [w["code"] for w in acted["warnings"]]
    assert codes == [upgrade_cli.KEYWORD_RULE, upgrade_cli.UPGRADED]
    assert "'jazz'" in acted["warnings"][0]["message"]
    after = taxonomy.load_taxonomy(path.read_text(encoding="utf-8"))
    assert "jazz" in after.bucket_ids()
    assert [r.bucket for r in after.fuzzy if r.keyword == "jazz"] == ["non_electronic"]


def test_an_abort_writes_nothing(configured):
    path = write_active(configured, behind())
    run_id, _ = _asked()
    _decided(run_id, "abort")
    code, acted = drive(["--run", run_id, *VERB])
    assert acted["outcome"] == "no_op", acted
    assert path.read_text(encoding="utf-8") == behind()
    assert _backups(path) == []


def test_a_copy_edited_between_the_answer_and_the_write_is_refused_as_stale(configured):
    path, run_id = _resumed(configured, behind())
    edited = behind().replace('display = "R&B"', 'display = "R&B Edited By Hand"', 1)
    path.write_text(edited, encoding="utf-8")
    code, acted = drive(["--run", run_id, *VERB])
    assert acted["cause"]["reason"] == "decision-stale", acted
    assert path.read_text(encoding="utf-8") == edited
    assert _backups(path) == []


@pytest.mark.parametrize("broken", [False, True], ids=["no-copy-is-given-nothing", "copy-that-does-not-load"])
def test_a_copy_that_cannot_be_planned_is_refused_before_the_gate(configured, broken):
    path = config.state_path("taxonomy_active", configured)
    assert not path.exists()
    if broken:
        write_active(configured, behind().replace('id = "rnb"', 'id = "R and B"', 1))
    code, refused = drive(VERB)
    assert refused["cause"]["reason"] == "config-unusable", refused
    assert code != int(ExitCode.DECISION_REQUIRED)
    assert path.exists() is broken
    if broken:
        assert _backups(path) == []


def test_the_digest_is_a_function_of_the_two_texts_alone():
    """The payload takes no path, so a rehearsal on a copy matches the live plan."""
    one = upgrade_cli.payload(_plan(behind()))
    two = upgrade_cli.payload(_plan(behind()))
    assert one["digest"] == two["digest"]
    other = upgrade_cli.payload(_plan(live_shaped()))
    assert other["digest"] != one["digest"]


def test_a_backup_never_takes_an_earlier_backups_name(tmp_path):
    from datetime import datetime

    path = tmp_path / "taxonomy.toml"
    now = datetime(2026, 10, 10, 14, 5, 12)
    first = upgrade_cli.backup_path(path, now)
    assert first.name == "taxonomy.toml.2026-10-10T140512.bak"
    first.write_text("x", encoding="utf-8")
    second = upgrade_cli.backup_path(path, now)
    assert second != first and second.parent == path.parent
    assert not second.exists()


def _disagreeing(cfg):
    """A loader refusing the copy the planner just wrote."""
    raise refuse("config-unusable", "a loader that disagrees with the planner")


def test_a_copy_that_does_not_read_back_is_replaced_by_the_one_it_replaced(configured, monkeypatch):
    path, run_id = _resumed(configured, behind())
    monkeypatch.setattr(active_taxonomy, "load", _disagreeing)
    code, acted = drive(["--run", run_id, *VERB])
    assert acted["cause"]["reason"] == "internal-error", acted
    assert "put back" in acted["cause"]["message"]
    assert path.read_text(encoding="utf-8") == behind()
    (kept,) = _backups(path)
    assert kept.read_text(encoding="utf-8") == behind()


def test_a_crlf_copy_is_kept_byte_for_byte_and_upgraded_in_its_own_line_ending(configured):
    crlf = behind().replace("\n", "\r\n")
    path, run_id = _resumed(configured, crlf)
    acted = _acted(run_id)
    (kept,) = _backups(path)
    assert kept.read_bytes() == crlf.encode("utf-8")
    written = path.read_bytes()
    assert written.count(b"\n") == written.count(b"\r\n")
    assert upgrade_cli.as_read(written) == _plan(behind()).after
    assert "line endings" not in str(acted["warnings"])


def test_a_crlf_copy_plans_the_digest_its_lf_twin_does(configured):
    """A rehearsal on a copy checked out with the other line ending still matches."""
    write_active(configured, behind())
    _, lf = _asked()
    write_active(configured, behind().replace("\n", "\r\n"))
    _, crlf = _asked()
    assert lf["cause"]["detail"]["shown"]["digest"] == crlf["cause"]["detail"]["shown"]["digest"]


def test_mixed_line_endings_are_written_as_lf_and_said(configured):
    mixed = behind().replace("\n", "\r\n", 1)
    path, run_id = _resumed(configured, mixed)
    acted = _acted(run_id)
    (kept,) = _backups(path)
    assert kept.read_bytes() == mixed.encode("utf-8")
    assert b"\r" not in path.read_bytes()
    assert "mixed line endings were written as LF" in str(acted["warnings"])


def test_an_edit_after_the_second_plan_is_refused_as_stale(configured, monkeypatch):
    path, run_id = _resumed(configured, behind())
    edited = behind().replace('display = "R&B"', 'display = "R&B Edited By Hand"', 1)
    calls = []
    real = upgrade.planned

    def planned_then_edited(cfg):
        out = real(cfg)
        calls.append(1)
        if len(calls) == 2:
            path.write_text(edited, encoding="utf-8")
        return out

    monkeypatch.setattr(upgrade, "planned", planned_then_edited)
    code, acted = drive(["--run", run_id, *VERB])
    assert len(calls) == 2
    assert acted["cause"]["reason"] == "decision-stale", acted
    assert path.read_text(encoding="utf-8") == edited
    assert _backups(path) == []


def test_a_restore_that_fails_says_so_and_names_the_backup(configured, monkeypatch):
    path, run_id = _resumed(configured, behind())
    writes = []
    real = config.atomic_write_bytes

    def full_on_the_restore(payload, target, **kwargs):
        if target == path:
            writes.append(payload)
            if len(writes) == 2:
                raise OSError(28, "No space left on device")
        return real(payload, target, **kwargs)

    monkeypatch.setattr(active_taxonomy, "load", _disagreeing)
    monkeypatch.setattr(config, "atomic_write_bytes", full_on_the_restore)
    code, acted = drive(["--run", run_id, *VERB])
    cause = acted["cause"]
    assert cause["reason"] == "internal-error", acted
    (kept,) = _backups(path)
    assert "failed too" in cause["message"] and "No space left" in cause["message"]
    assert str(kept) in cause["message"]
    assert cause["detail"]["restored"] is False
    assert kept.read_text(encoding="utf-8") == behind()


def test_the_read_back_names_a_copy_it_cannot_read(configured, tmp_path):
    directory = tmp_path / "a-directory"
    directory.mkdir()
    problem = upgrade_cli._read_back(configured, directory, b"")
    assert problem is not None and "directory" in problem.lower()


def test_the_read_back_names_a_copy_that_is_not_utf8(configured):
    raw = b"schema_version = 4\n\xff\xfe\n"
    path = write_active(configured, "")
    path.write_bytes(raw)
    problem = upgrade_cli._read_back(configured, path, raw)
    assert problem is not None and "utf" in problem.lower(), problem


# U244: a source's vocabulary table the copy lacks, added whole and never over one it holds.

DISCOGS_START = "# DISCOGS' STYLES (U244)."


def without_discogs(text: str) -> str:
    """``text`` as a copy made before U244 has it: no Discogs table at its end."""
    assert text.count(DISCOGS_START) == 1
    head, _, tail = text.partition(DISCOGS_START)
    assert "\n[" not in tail.split("[vocabulary.discogs]", 1)[1], "the table is the last one"
    return head.rstrip("\n") + "\n"


def _shipped_table(source: str) -> dict:
    return tomllib.loads(_shipped())["vocabulary"][source]


def test_a_copy_made_before_u244_gains_the_discogs_table_whole():
    copy = without_discogs(_shipped())
    assert taxonomy.load_taxonomy(copy).vocabulary("discogs") is None
    found = _plan(copy)
    assert found.vocabularies == ("discogs",)
    assert found.held == ()
    assert found.behind and found.writes
    assert found.missing_vocabularies == ("discogs",)
    assert (found.classes, found.buckets) == ((), ())
    after = tomllib.loads(found.after)
    assert after["vocabulary"]["discogs"] == _shipped_table("discogs")
    assert taxonomy.load_taxonomy(found.after).vocabulary("discogs") is not None
    assert found.after.startswith(copy), "every line the copy held is kept, in order"
    assert DISCOGS_START in found.after, "the table's comments come with it"
    assert _plan(found.after).writes is False, "a rerun plans nothing"
    assert "it lacks the vocabulary table(s) [vocabulary.discogs]" in upgrade.gap(found)
    assert "adds [vocabulary.discogs]" in upgrade.remedy(found)


def test_the_copys_own_edits_are_kept_when_the_table_is_added():
    copy = _retag(without_discogs(_shipped()), "Rock", "Rock", "Folk")
    copy = copy.replace('display = "R&B"', 'display = "R&B Edited By Hand"', 1)
    found = _plan(copy)
    assert found.vocabularies == ("discogs",)
    kept = taxonomy.load_taxonomy(found.after)
    deezer = kept.vocabulary("deezer")
    assert deezer is not None and deezer["rock"].tag == "Folk"
    assert _bucket(found.after, "rnb").display == "R&B Edited By Hand"
    old = tomllib.loads(copy)
    new = tomllib.loads(found.after)
    assert {k: v for k, v in old.items() if k != "vocabulary"} == {
        k: v for k, v in new.items() if k != "vocabulary"
    }
    assert new["vocabulary"]["deezer"] == old["vocabulary"]["deezer"]


def test_a_discogs_table_the_copy_declares_is_never_touched():
    edited = _retag(_shipped(), "Techno", "Techno", "Tech House")
    found = _plan(edited)
    assert found.vocabularies == ()
    assert not found.behind and not found.writes
    assert found.after == edited


def test_an_empty_discogs_table_the_copy_declares_is_its_choice():
    for empty in ("words = []", "words = [\n]"):
        copy = without_discogs(_shipped()) + f"\n[vocabulary.discogs]\n{empty}\n"
        found = _plan(copy)
        assert found.vocabularies == () and not found.writes
        assert found.held == () and not found.behind, "nor is it offered the later rows (U1208)"


def before_r799() -> str:
    """The shipped text as a copy made before R-799 has it: no source's vocabulary table."""
    start = "# A SOURCE'S OWN VOCABULARY (R-799)."
    assert _shipped().count(start) == 1
    return _shipped().partition(start)[0].rstrip("\n") + "\n"


def test_a_copy_made_before_r799_gains_both_tables():
    copy = before_r799()
    found = _plan(copy)
    assert found.vocabularies == ("deezer", "discogs")
    after = tomllib.loads(found.after)["vocabulary"]
    assert after == {"deezer": _shipped_table("deezer"), "discogs": _shipped_table("discogs")}


def test_a_table_whose_row_names_no_folder_in_the_copy_is_held_with_the_loaders_words():
    """The copy renamed Techno, so the table's Techno row names no folder and would not load."""
    copy = without_discogs(_shipped()).replace('display = "Techno"', 'display = "Techno By Hand"', 1)
    taxonomy.load_taxonomy(copy)
    found = _plan(copy)
    assert found.vocabularies == ()
    (held,) = found.held
    assert (held.kind, held.id) == (upgrade.VOCABULARY, "discogs")
    assert any("Techno" in reason for reason in held.reasons)
    assert found.after == copy, "nothing is written around a held table"
    assert found.missing_vocabularies == ("discogs",) and found.behind
    assert "[vocabulary.discogs] is held" in upgrade.remedy(found)


def test_a_copy_that_declares_its_vocabulary_inline_is_held_not_forced():
    copy = before_r799()
    line = f"schema_version = {taxonomy.load_taxonomy(copy).schema_version}\n"
    assert copy.count(line) == 1
    inline = 'vocabulary = { deezer = { words = [{ word = "Rock", tag = "Rock" }] } }\n'
    copy = copy.replace(line, line + inline)
    assert taxonomy.load_taxonomy(copy).vocabulary("deezer") is not None
    found = _plan(copy)
    (held,) = found.held
    assert (held.kind, held.id) == (upgrade.VOCABULARY, "discogs")
    assert "could not take [vocabulary.discogs]" in held.reasons[0]
    assert found.after == copy


def test_every_shipped_table_cuts_whole_and_a_missing_one_refuses():
    for source in tomllib.loads(_shipped())["vocabulary"]:
        cut = upgrade.cut_table(_shipped(), source)
        assert tomllib.loads(cut)["vocabulary"][source] == _shipped_table(source)
    with pytest.raises(ValueError):
        upgrade.cut_table(_shipped(), "juno")


def test_the_verb_asks_then_adds_the_discogs_table(configured):
    copy = without_discogs(_shipped())
    path = write_active(configured, copy)
    run_id, refused = _asked()
    shown = refused["cause"]["detail"]["shown"]
    assert {(i["kind"], i["id"], i["change"]) for i in shown["items"]} == {
        ("vocabulary", "discogs", "add")
    }
    _decided(run_id, "approve")
    acted = _acted(run_id)
    assert acted["data"]["totals"]["vocabularies"] == 1
    assert path.read_text(encoding="utf-8") == _plan(copy).after
    assert "[vocabulary.discogs]" in acted["warnings"][0]["message"]


def test_a_copy_made_before_u133_takes_the_discogs_table_and_loads_after_the_holds_edits():
    """U244 round two: no Discogs row may write Jazz, a sub only in that copy."""
    first = _plan(without_discogs(before_jazz()))
    assert first.vocabularies == ("discogs",)
    assert [held.id for held in first.held] == ["jazz"]
    by_hand = _swap(_without_jazz_words(first.after), JAZZ_VOCABULARY_ROW, "")
    taxonomy.load_taxonomy(by_hand)
    second = _plan(by_hand)
    assert second.buckets == ("jazz",) and second.held == ()
    assert taxonomy.load_taxonomy(second.after).vocabulary("discogs") is not None


# U1208: the rows the Discogs table gained later, added inside a table the copy holds.

LATER = upgrade.LATER_ROWS["discogs"]
OPENING = "[vocabulary.discogs]\nwords = [\n"


def _discogs(text: str) -> dict[str, str]:
    return {row["word"]: row["tag"] for row in tomllib.loads(text)["vocabulary"]["discogs"]["words"]}


def _row(word: str) -> str:
    """The shipped line of one Discogs row."""
    (line,) = [
        line for line in _shipped().partition(DISCOGS_START)[2].splitlines(keepends=True)
        if f'word = "{word}"' in line
    ]
    return line


def before_u1208(text: str) -> str:
    """``text`` as a copy made before U1208 has it: the Discogs table without the later rows."""
    for word in LATER:
        text = _swap(text, _row(word), "")
    return text


def test_a_copy_holding_the_discogs_table_gains_the_later_rows_and_keeps_every_line():
    copy = before_u1208(_shipped())
    found = _plan(copy)
    assert found.rows == tuple(("discogs", word) for word in LATER) and len(LATER) == 6
    assert (found.vocabularies, found.held, found.buckets) == ((), (), ())
    assert found.behind and found.writes
    assert _discogs(found.after) == _discogs(_shipped())
    assert _subsequence(copy.splitlines(), found.after.splitlines())
    assert "the [vocabulary.discogs] row 'Neo Soul'" in upgrade.gap(found)
    assert "adds the [vocabulary.discogs] row 'Contemporary R&B'" in upgrade.remedy(found)
    again = _plan(found.after)
    assert not again.behind and not again.writes, "a rerun plans nothing"


def test_the_first_discogs_rows_and_the_later_ones_are_all_the_shipped_table_holds():
    """A row added to the table and not named in LATER_ROWS would reach no copy that holds it."""
    assert list(_discogs(_shipped())) == [
        "Nu-Disco", "Italo-Disco", "Boogie", "Electro", "Leftfield", "Acid House", "Techno",
        "Garage House", "Soulful House", "Progressive Trance", "Progressive Rock",
        "Progressive Metal", "Heavy Metal", *LATER,
    ]


def test_a_row_a_person_edited_or_took_out_is_left_as_it_is():
    """Neo Soul kept as they file it, in their own case; Boogie, a first row, stays out."""
    copy = _swap(before_u1208(_shipped()), _row("Boogie"), "")
    copy = _swap(copy, OPENING, OPENING + '  { word = "neo soul", tag = "R&B" },\n')
    copy = _swap(copy, 'word = "Techno", tag = "Techno"', 'word = "Techno", tag = "Tech House"')
    found = _plan(copy)
    after = _discogs(found.after)
    assert [word for _, word in found.rows] == [word for word in LATER if word != "Neo Soul"]
    assert after["neo soul"] == "R&B" and "Neo Soul" not in after
    assert "Boogie" not in after and after["Techno"] == "Tech House"


@pytest.mark.parametrize("table", ["held", "lacked"])
def test_a_word_the_copy_files_by_an_alias_of_its_own_takes_no_row(table):
    """The table is asked before the aliases, so a row would override the person's own answer."""
    copy = before_u1208(_shipped()) if table == "held" else without_discogs(_shipped())
    copy = _swap(copy, 'tag_aliases = [\n  "rnb",\n', 'tag_aliases = [\n  "rnb",\n  "neo soul",\n')
    found = _plan(copy)
    assert found.writes and "Neo Soul" not in _discogs(found.after)
    assert "Soul-Jazz" in _discogs(found.after)
    after = taxonomy.load_taxonomy(found.after)
    assert routing.suggest_tag(after, "Neo Soul", source="discogs").tag == "R&B"


@pytest.mark.parametrize("table", ["held", "lacked"])
def test_a_copy_lacking_a_folder_loads_with_the_word_unmapped_until_the_folder_arrives(table):
    """Jazz is still a style of NonElectronic there, and its bucket is held."""
    old = before_jazz()
    copy = old if table == "held" else without_discogs(old)
    first = _plan(copy)
    assert [held.id for held in first.held] == ["jazz"]
    after = taxonomy.load_taxonomy(first.after)
    assert "Soul-Jazz" not in _discogs(first.after) and "Neo Soul" in _discogs(first.after)
    assert routing.suggest_tag(after, "Soul-Jazz", source="discogs").off_taxonomy
    by_hand = _swap(_without_jazz_words(first.after), JAZZ_VOCABULARY_ROW, "")
    second = _plan(by_hand)
    assert second.buckets == ("jazz",) and second.rows == (("discogs", "Soul-Jazz"),)
    then = taxonomy.load_taxonomy(second.after)
    assert routing.suggest_tag(then, "Soul-Jazz", source="discogs").bucket_id == "jazz"


def test_a_table_in_a_shape_the_verb_does_not_edit_is_held_with_the_rows_to_write():
    """Two rows sharing the opening line: nothing is written, and the hand edit loads."""
    copy = _swap(before_u1208(_shipped()), OPENING, OPENING.rstrip("\n"))
    taxonomy.load_taxonomy(copy)
    found = _plan(copy)
    (held,) = found.held
    assert (held.kind, held.id) == (upgrade.VOCABULARY_ROW, "discogs")
    assert found.behind and not found.writes and found.rows == ()
    (reason,) = held.reasons
    for word in LATER:
        assert _row(word).strip() in reason
    by_hand = _swap(copy, "[vocabulary.discogs]\nwords = [", OPENING + "".join(map(_row, LATER)))
    assert not _plan(by_hand).behind
    assert "what [vocabulary.discogs] gained since is held" in upgrade.remedy(found)
    assert "it lacks what [vocabulary.discogs] gained since" in upgrade.gap(found)
    (said,) = upgrade_cli._held(found)
    assert said["message"].startswith("what [vocabulary.discogs] gained since from the shipped")
    assert "[vocabulary.discogs] is written in a shape" in upgrade.remedy(found)


def test_rows_never_land_in_the_next_sources_table():
    """The Discogs table on one line above Deezer's, whose rows do open on a line of their own."""
    deezer = "[vocabulary.deezer]\nwords = [\n"
    one_line = '[vocabulary.discogs]\nwords = [{ word = "Boogie", tag = "Nu Disco / Indie Dance" }]\n\n'
    copy = _swap(without_discogs(_shipped()), deezer, one_line + deezer)
    found = _plan(copy)
    assert [held.kind for held in found.held] == [upgrade.VOCABULARY_ROW]
    assert not found.writes


def test_a_mistyped_rule_of_the_copys_own_for_a_later_word_does_not_stop_the_upgrade():
    copy = before_u1208(_shipped())
    copy += '\n[[suggest]]\nequals = ["neo soul"]\ndecline = "skip"\n'
    found = _plan(copy)
    assert [word for _, word in found.rows] == [word for word in LATER if word != "Neo Soul"]


def test_the_verb_asks_then_adds_the_later_rows(configured):
    copy = before_u1208(_shipped())
    path = write_active(configured, copy)
    run_id, refused = _asked()
    shown = refused["cause"]["detail"]["shown"]
    assert {"kind": "vocabulary_row", "id": "Neo Soul", "source": "discogs", "change": "add"} in shown["items"]
    assert len(shown["items"]) == 6
    _decided(run_id, "approve")
    acted = _acted(run_id)
    assert acted["data"]["totals"]["rows"] == 6
    assert path.read_text(encoding="utf-8") == _plan(copy).after
    assert "the [vocabulary.discogs] row 'Neo Soul'" in acted["warnings"][0]["message"]


# U1125: the Peak band's own table, [energy.peak], added whole and never over one the copy holds.

PEAK = ("energy", "peak")


def before_u1125() -> str:
    """The shipped text as a copy made before U1125 has it: version 5 and no Peak band."""
    return _version(before_peak(_shipped()), 5)


def _shipped_peak() -> dict:
    return tomllib.loads(_shipped())["energy"]["peak"]


def test_a_version_5_copy_gains_the_peak_band_and_version_6_and_keeps_every_line():
    copy = before_u1125()
    loaded = taxonomy.load_taxonomy(copy)
    assert loaded.schema_version == 5 and loaded.energy.peak is None
    found = _plan(copy)
    assert (found.from_version, found.to_version, found.shipped_version) == (5, 6, 6)
    assert found.tables == ("energy.peak",)
    assert found.missing_tables == ("energy.peak",)
    assert (found.classes, found.buckets, found.vocabularies, found.held) == ((), (), (), ())
    assert found.behind and found.writes
    after = taxonomy.load_taxonomy(found.after)
    assert after.schema_version == 6
    assert after.energy.peak == taxonomy.load_taxonomy(_shipped()).energy.peak
    # Every line the copy held is kept byte for byte, only its version line raised.
    raised = copy.replace("schema_version = 5\n", "schema_version = 6\n", 1)
    assert raised != copy and found.after.startswith(raised)
    assert found.after.count("# Added by crate taxonomy upgrade") == 1
    # The table alone joined [energy]; every other key reads as it did.
    old, new = tomllib.loads(raised), tomllib.loads(found.after)
    assert {k: v for k, v in old.items() if k != "energy"} == {
        k: v for k, v in new.items() if k != "energy"
    }
    assert new["energy"] == {**old["energy"], "peak": _shipped_peak()}
    # A rerun plans nothing.
    again = _plan(found.after)
    assert not again.writes and not again.behind and again.after == found.after


def test_the_peak_bands_cut_carries_its_comment_paragraph_and_a_missing_table_refuses():
    cut = upgrade.cut_child(_shipped(), *PEAK)
    assert cut.startswith(PEAK_START)
    assert "NO ENERGY LEVEL FILES A TRACK INTO" in cut and "Needs schema_version 6." in cut
    assert cut.rstrip("\n").endswith('display_labelled = "Peak Energy"')
    assert tomllib.loads(cut) == {"energy": {"peak": _shipped_peak()}}
    assert _plan(before_u1125()).after.endswith(cut), "the copy takes the cut as it is"
    with pytest.raises(ValueError, match=r"declares no \[energy.summit\] table"):
        upgrade.cut_child(_shipped(), "energy", "summit")


def test_the_words_for_a_copy_that_lacks_only_the_peak_band():
    found = _plan(before_u1125())
    assert upgrade.gap(found) == (
        "the active copy states schema_version 5 and the shipped 'default' template "
        "states 6; it lacks the Peak band [energy.peak]"
    )
    assert upgrade.remedy(found) == (
        "crate taxonomy upgrade raises schema_version to 6 and adds the Peak band "
        "[energy.peak], never changing an entry the copy holds"
    )


def test_a_peak_band_the_copy_declares_is_never_touched_whatever_it_says():
    old = 'id = "peak"\ndisplay = "Peak"\ndisplay_labelled = "Peak Energy"\n'
    assert _shipped().count(old) == 1
    edited = _shipped().replace(old, 'id = "summit"\ndisplay = "Summit"\n')
    assert taxonomy.load_taxonomy(edited).energy.peak == taxonomy.PeakBand("summit", "Summit")
    found = _plan(edited)
    assert found.tables == () and found.missing_tables == ()
    assert not found.behind and not found.writes
    assert found.after == edited


def test_a_copy_with_the_peak_band_plans_the_items_and_totals_it_always_did():
    """The new kind adds no item to a plan that adds no table, so its digest is as it was."""
    current = upgrade_cli.payload(_plan(_shipped()))
    assert current["items"] == [] and current["totals"]["tables"] == 0
    listed = upgrade_cli.payload(_plan(without_discogs(_shipped())))["items"]
    assert listed == [{"kind": "vocabulary", "id": "discogs", "change": "add"}]


def test_a_version_line_that_cannot_be_raised_holds_the_peak_band_with_the_loaders_words():
    copy = before_u1125().replace("schema_version = 5\n", '"schema_version" = 5\n', 1)
    assert taxonomy.load_taxonomy(copy).schema_version == 5
    found = _plan(copy)
    assert found.tables == () and found.to_version == 5
    assert [(h.kind, h.id) for h in found.held] == [
        ("schema_version", "6"), (upgrade.TABLE, "energy.peak"),
    ]
    assert any("write schema_version = 6" in reason for reason in found.held[1].reasons)
    assert found.after == copy, "nothing is written around what is held"
    assert found.missing_tables == ("energy.peak",) and found.behind
    assert "the Peak band [energy.peak] is held" in upgrade.remedy(found)
    assert "it lacks the Peak band [energy.peak]" in upgrade.gap(found)


INLINE_ENERGY = (
    'energy = { enabled = true, scale_max = 10, bands = [{ id = "low", display = "Low", max = 3 }, '
    '{ id = "med", display = "Med", max = 6 }, { id = "high", display = "High", max = 10 }], '
    'no_energy_sub = { id = "unsorted", display = "Unsorted" }, rating = { cuts = ['
    "{ max = 2, rating = 51 }, { max = 4, rating = 102 }, { max = 6, rating = 153 }, "
    "{ max = 8, rating = 204 }, { max = 10, rating = 255 }] } }\n"
)


def inline_energy() -> str:
    """``before_u1125`` with its energy written inline, a table no header can add to."""
    copy = before_u1125()
    text = _without(copy, "[energy]\n", PEAK_END)
    line = "schema_version = 5\n"
    assert text.count(line) == 1
    text = text.replace(line, line + INLINE_ENERGY)
    assert tomllib.loads(text)["energy"] == tomllib.loads(copy)["energy"]
    return text


def test_a_copy_that_declares_its_energy_inline_is_held_not_forced():
    copy = inline_energy()
    assert taxonomy.load_taxonomy(copy).energy == taxonomy.load_taxonomy(before_u1125()).energy
    found = _plan(copy)
    (held,) = found.held
    assert (held.kind, held.id) == (upgrade.TABLE, "energy.peak")
    assert "could not take [energy.peak]" in held.reasons[0]
    assert "add it by hand from the shipped template" in held.reasons[0]
    assert found.tables == ()
    # The version is raised all the same, and nothing else is written.
    assert found.after == copy.replace("schema_version = 5\n", "schema_version = 6\n", 1)
    assert taxonomy.load_taxonomy(found.after).energy.peak is None


def test_a_folder_that_already_holds_a_playlist_of_the_bands_name_holds_it():
    """The copy named a class Peak, so the band would be that playlist in every energy folder."""
    old = 'id = "candy"\ndisplay = "Candy"\n'
    assert before_u1125().count(old) == 1
    copy = before_u1125().replace(old, 'id = "candy"\ndisplay = "Peak"\n')
    taxonomy.load_taxonomy(copy)
    found = _plan(copy)
    (held,) = found.held
    assert (held.kind, held.id) == (upgrade.TABLE, "energy.peak")
    assert any(
        "its name 'Peak' in [[bucket]] deep_house is already the name" in reason
        for reason in held.reasons
    )
    assert found.tables == ()
    assert taxonomy.load_taxonomy(found.after).energy.peak is None
    assert "the Peak band [energy.peak] is held" in upgrade.remedy(found)


def test_a_text_with_no_energy_table_holds_the_band_rather_than_declare_one():
    """The loader refuses such a copy before the planner runs; the step is held to it alone."""
    held: list[upgrade.Held] = []
    text = "schema_version = 6\n"
    after, added = upgrade._child_tables(text, _shipped(), tomllib.loads(_shipped()), "# m", held)
    assert (after, added) == (text, ())
    (one,) = held
    assert (one.kind, one.id) == (upgrade.TABLE, "energy.peak")
    assert "declares no [energy] table" in one.reasons[0]


LABELS = (
    'energy = { enabled = true, band_display = { low = "Low Energy", med = "Med Energy", '
    'high = "High Energy" } }\n'
)


def test_a_bucket_the_copy_labels_reads_peak_energy_after_the_upgrade_with_no_hand_edit():
    """The live copy labels its House folder's bands, which the shipped template does not."""
    line = 'id = "house_funky_disco"\ndisplay = "House / Funky House / Disco"\n'
    assert before_u1125().count(line) == 1
    copy = before_u1125().replace(line, line + LABELS)
    labelled = _bucket(copy, "house_funky_disco")
    assert labelled.energy.band_display["high"] == "High Energy"
    found = _plan(copy)
    assert found.tables == ("energy.peak",) and found.held == ()
    after = taxonomy.load_taxonomy(found.after)
    assert _bucket(found.after, "house_funky_disco") == labelled, "the bucket is as the copy had it"
    place = taxonomy.peak_place(after.bucket("house_funky_disco"), after.energy)
    assert place == taxonomy.Sub("peak", "Peak Energy")
    plain = taxonomy.peak_place(after.bucket("deep_house"), after.energy)
    assert plain == taxonomy.Sub("peak", "Peak")
    assert taxonomy.band_places(after.bucket("house_funky_disco"), after.energy) == {
        "low": "Low Energy", "med": "Med Energy", "high": "High Energy",
        "unsorted": "Unsorted", "peak": "Peak Energy",
    }


def test_the_verb_asks_then_adds_the_peak_band(configured):
    copy = before_u1125()
    path = write_active(configured, copy)
    run_id, refused = _asked()
    shown = refused["cause"]["detail"]["shown"]
    assert {(i["kind"], i["id"], i["change"]) for i in shown["items"]} == {
        ("schema_version", "6", "raise"), ("table", "energy.peak", "add"),
    }
    assert path.read_text(encoding="utf-8") == copy, "the gate wrote nothing"
    _decided(run_id, "approve")
    acted = _acted(run_id)
    assert acted["data"]["totals"]["tables"] == 1
    assert [w["code"] for w in acted["warnings"]] == [upgrade_cli.UPGRADED]
    assert "declares the Peak band [energy.peak]" in acted["warnings"][0]["message"]
    assert path.read_text(encoding="utf-8") == _plan(copy).after
    assert active_taxonomy.load(configured).energy.peak is not None
    code, again = drive(VERB)
    assert again["outcome"] == "no_op"
    assert [w["code"] for w in again["warnings"]] == [upgrade_cli.NOTHING_TO_UPGRADE]


def test_the_verb_says_a_held_peak_band_by_its_name_and_writes_around_it(configured):
    path, run_id = _resumed(configured, inline_energy())
    acted = _acted(run_id)
    assert [w["code"] for w in acted["warnings"]] == [upgrade_cli.HELD, upgrade_cli.UPGRADED]
    said = acted["warnings"][0]["message"]
    assert said.startswith("the Peak band [energy.peak] from the shipped 'default' template was not added")
    assert "Peak band" not in acted["warnings"][1]["message"]
    assert taxonomy.load_taxonomy(path.read_text(encoding="utf-8")).energy.peak is None


def test_a_crlf_copy_gains_the_peak_band_in_its_own_line_ending(configured):
    crlf = before_u1125().replace("\n", "\r\n")
    path, run_id = _resumed(configured, crlf)
    _acted(run_id)
    (kept,) = _backups(path)
    assert kept.read_bytes() == crlf.encode("utf-8")
    written = path.read_bytes()
    assert written.count(b"\n") == written.count(b"\r\n")
    assert upgrade_cli.as_read(written) == _plan(before_u1125()).after
    assert b"[energy.peak]\r\n" in written
