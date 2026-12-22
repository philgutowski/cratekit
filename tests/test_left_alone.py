"""U1169: the separator tracks in the tools folder stay out of the genre tree.

An attended resort, after a visit's adopt, planned three silent separators,
whose title, artist, album and genre are each a row of hyphens, into the
fallback bucket, so the resort was held. Routing now asks one question before
it chooses a bucket, read by every filer: a track whose file is under the
tools folder, or whose genre is punctuation alone, is left alone and named.

Expected values come from the brief (the tools folder ``Music/Tools``, the
fallback ``Electronica / Other / Unsorted``), are literals, or were measured on
the base before this card, never asked of the code under test. D1 applies:
every name here is made up.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from cratekit.adopt import collection
from cratekit.adopt import plan as adopt_plan
from cratekit.adopt import scan as adopt_scan
from cratekit.adopt.scan import Disposition, Readability
from cratekit.core import config, preflight, routing, session, taxonomy
from cratekit.core.config import ConfigInvalid
from cratekit.core.exit_codes import ExitCode
from cratekit.organize import mirror_edits
from cratekit.write import rebuild, routing_pass
from tests import adopt_fixtures
from tests.cli_drive import approve_and_queue, drive
from tests.test_adopt_outside_root import _cut_over
from tests.test_adopt_workers import APPLY, GATE, _configured, _memberships, _resume
from tests.test_adopt_workers import _platform_seams as _platform_seams
from tests.test_adopt_workers import _reader_cache as _reader_cache
from tests.test_adopt_workers import _release_process_locks as _release_process_locks
from tests.test_adopt_workers import library as library
from tests.test_config import valid_data

DECLARED = taxonomy.default_taxonomy()
ROOT = Path("/vol/lib")
#: The brief's tools folder, under the library root.
TOOLS = str(ROOT / "Music" / "Tools")
#: The separator's genre, ten hyphens.
HYPHENS = "-" * 10
#: The fallback the brief names, as the folder and the playlist a track lands in.
FALLBACK = ("Electronica / Other", "Unsorted")


# ── The one question ──


@pytest.mark.parametrize(
    ("genre", "path", "tools", "expected"),
    [
        pytest.param(HYPHENS, f"{TOOLS}/separator-a.flac", TOOLS, "tools-folder", id="separator"),
        pytest.param("Deep House", f"{TOOLS}/divider.flac", TOOLS, "tools-folder", id="tools-genre"),
        pytest.param(HYPHENS, "/vol/lib/Music/a.flac", TOOLS, "punctuation-genre", id="hyphens"),
        pytest.param(" - . / ", "/vol/lib/Music/a.flac", TOOLS, "punctuation-genre", id="marks"),
        pytest.param(HYPHENS, None, None, "punctuation-genre", id="no-config"),
        pytest.param("", "/vol/lib/Music/a.flac", TOOLS, None, id="blank"),
        pytest.param(None, "/vol/lib/Music/a.flac", TOOLS, None, id="none"),
        pytest.param("   ", "/vol/lib/Music/a.flac", TOOLS, None, id="spaces"),
        pytest.param("Deep House", "/vol/lib/Music/a.flac", TOOLS, None, id="ordinary"),
        pytest.param("Drum & Bass", "/vol/lib/Music/a.flac", TOOLS, None, id="letters"),
        pytest.param("2-Step", "/vol/lib/Music/a.flac", TOOLS, None, id="digit"),
        pytest.param("1990", "/vol/lib/Music/a.flac", TOOLS, None, id="digits-alone"),
        pytest.param("Deep House", "/vol/lib/Music/Toolsmith/a.flac", TOOLS, None, id="sibling"),
        pytest.param("Deep House", "/vol/lib/Music/Tools", TOOLS, None, id="the-folder"),
        pytest.param("Deep House", "/vol/lib/Music/Tools/../a.flac", TOOLS, None, id="dots"),
        pytest.param("Deep House", "/vol/lib/music/tools/a.flac", TOOLS, "tools-folder", id="case"),
        pytest.param("Deep House", f"{TOOLS}/a.flac", f"{TOOLS}/", "tools-folder", id="slash"),
        pytest.param(
            "Deep House", "/vol/lib/Cafe\u0301/a.flac", "/vol/lib/Caf\u00e9", "tools-folder",
            id="nfc",
        ),
        pytest.param("Deep House", f"{TOOLS}/a.flac", None, None, id="no-tools"),
    ],
)
def test_left_alone_answers_why_or_none(genre, path, tools, expected):
    found = routing.left_alone(genre, path=path, tools=tools)
    assert (None if found is None else found.value) == expected


# ── The derivation every tree filer reads ──


def _destinations(truths, tools=TOOLS) -> dict[str, set[tuple[str, str]]]:
    placements, _gaps = rebuild.derive_from_taxonomy(
        DECLARED, truths, vocal_threshold=None, tools=tools
    )
    found: dict[str, set[tuple[str, str]]] = {}
    for placement in placements:
        found.setdefault(placement.location, set()).add(
            routing_pass.destination(DECLARED, placement.bucket, placement.sub)
        )
    return found


def test_the_derivation_places_what_routing_leaves_alone_nowhere():
    """A separator under the tools folder and a hyphen genre track elsewhere file
    into no tree; a track with no genre still lands in the fallback, as now."""
    separator = rebuild.Truth(location=f"{TOOLS}/separator-a.flac", genre=HYPHENS)
    divider = rebuild.Truth(location=f"{TOOLS}/divider.flac", genre="Deep House", energy=6)
    hyphens = rebuild.Truth(location="/vol/lib/Music/hyphens.flac", genre=HYPHENS)
    untagged = rebuild.Truth(location="/vol/lib/Music/no-genre.flac", genre=None)
    ordinary = rebuild.Truth(location="/vol/lib/Music/ordinary.flac", genre="Deep House", energy=6)

    found = _destinations([separator, divider, hyphens, untagged, ordinary])

    assert separator.location not in found
    assert divider.location not in found
    assert hyphens.location not in found
    assert found[untagged.location] == {FALLBACK}
    assert found[ordinary.location], "an ordinary track filed nowhere"


def test_the_derivation_without_a_tools_folder_still_reads_the_genre():
    """A caller that reads no configuration files a tools folder track by its
    genre, and still leaves a separator's hyphens alone."""
    divider = rebuild.Truth(location=f"{TOOLS}/divider.flac", genre="Deep House", energy=6)
    separator = rebuild.Truth(location=f"{TOOLS}/separator-a.flac", genre=HYPHENS)
    found = _destinations([divider, separator], tools=None)
    assert divider.location in found
    assert separator.location not in found


def test_the_xml_bridge_reads_the_tools_folder(monkeypatch):
    """The export sweep routes by the same derivation, with the configured folder."""
    from types import SimpleNamespace

    from cratekit.write import routing_export

    def read_truth(path: Path) -> rebuild.Truth:
        return rebuild.Truth(location=str(path), genre="Deep House", energy=6)

    monkeypatch.setattr(rebuild, "read_truth", read_truth)
    monkeypatch.setattr(routing_export, "_readable_file", lambda location, _cfg: Path(location))
    cfg = SimpleNamespace(library=SimpleNamespace(tools_folder=TOOLS))
    warnings: list[dict[str, str]] = []
    decision = routing_export._decide(
        cfg,
        DECLARED,
        [("11", {"Location": f"{TOOLS}/divider.flac"}), ("12", {"Location": "/vol/lib/Music/a.flac"})],
        None,
        warnings,
    )
    assert "11" not in decision.destined
    assert "12" in decision.destined
    assert warnings == []


def test_a_left_alone_track_files_into_no_bucket():
    separator = rebuild.Truth(location=f"{TOOLS}/separator-a.flac", genre=HYPHENS)
    assert rebuild.filed_genres(DECLARED, separator, tools=TOOLS) == ()
    # A second genre files nothing either: the track as a whole is left alone.
    paired = rebuild.Truth(
        location=f"{TOOLS}/divider.flac", genre="Deep House", second_genre="Minimal"
    )
    assert rebuild.filed_genres(DECLARED, paired, tools=TOOLS) == ()


def test_the_message_names_the_file_under_the_root_and_why():
    tools = rebuild.left_alone_message(
        f"{TOOLS}/separator-a.flac", routing.LeftAlone.TOOLS_FOLDER, root=ROOT
    )
    genre = rebuild.left_alone_message(
        "/elsewhere/hyphens.flac", routing.LeftAlone.PUNCTUATION_GENRE, root=ROOT
    )
    assert tools == (
        "left alone: Music/Tools/separator-a.flac, not filed into the genre tree, "
        "since it is in the tools folder"
    )
    assert genre == (
        "left alone: /elsewhere/hyphens.flac, not filed into the genre tree, "
        "since its genre is punctuation alone"
    )


# ── The key ──


def test_the_tools_folder_defaults_to_music_tools_under_the_root():
    cfg = config.from_dict(valid_data(ROOT))
    assert cfg.library.tools_dir == "Music/Tools"
    # The suite's own root stands in for the volume, so it is read off the config.
    assert cfg.library.tools_folder == str(Path(cfg.library.root) / "Music" / "Tools")


def test_the_tools_folder_is_a_key():
    data = valid_data(ROOT)
    data["library"]["tools_dir"] = "Music/Dividers"
    cfg = config.from_dict(data)
    assert cfg.library.tools_folder == str(Path(cfg.library.root) / "Music" / "Dividers")


@pytest.mark.parametrize("value", ["/vol/elsewhere", "../outside", "Music/../..", "", ".", 5])
def test_a_tools_folder_not_under_the_root_is_refused(value):
    data = valid_data(ROOT)
    data["library"]["tools_dir"] = value
    with pytest.raises(ConfigInvalid, match="library.tools_dir"):
        config.from_dict(data)


# ── Adoption, and so the landing's filing ──


def _row(content_id: str, path: str, genre: str) -> adopt_scan.CollectionRow:
    return adopt_scan.CollectionRow(content_id=content_id, recorded=path, genre=genre, deleted=False)


def _scan(rows, *, probe=None, tools: str | None = TOOLS, **kwargs) -> list[adopt_scan.ScannedTrack]:
    return list(
        adopt_scan.scan_rows(
            rows,
            DECLARED,
            root=ROOT,
            probe=probe or (lambda _path: Readability.READABLE),
            energy_reader=lambda _path: 6,
            peak_reader=lambda _path: False,
            second_reader=adopt_scan.NO_SECOND_GENRE,
            tools=tools,
            **kwargs,
        )
    )


#: The rows the digest below was measured over, on the base and on this branch.
PINNED_ROWS = (
    ("c-1", "/vol/lib/Music/Puls One.flac", "Deep House"),
    ("c-2", "/vol/lib/Music/No Genre.flac", ""),
    ("c-3", "/vol/lib/Music/Puls Two.flac", "Minimal"),
)

#: ``plan.digest()`` over :data:`PINNED_ROWS`, measured on main at 9d74a5719,
#: before this card: a plan with no row left alone keeps its digest.
PINNED_DIGEST = "33d02d5c8dc33c4b"


def _plan(rows, **kwargs) -> adopt_plan.AdoptionPlan:
    return adopt_plan.build_adoption_plan(_scan(rows, **kwargs), DECLARED, tree=DECLARED.tree.id)


def test_the_census_leaves_a_separator_out_unprobed_and_names_it():
    probed: list[Path] = []

    def probe(path: Path) -> Readability:
        probed.append(path)
        return Readability.READABLE

    found = {
        track.content_id: track
        for track in _scan(
            [
                _row("sep", f"{TOOLS}/separator-a.flac", HYPHENS),
                _row("div", f"{TOOLS}/divider.flac", "Deep House"),
                _row("hyp", "/vol/lib/Music/hyphens.flac", HYPHENS),
                _row("none", "/vol/lib/Music/no-genre.flac", ""),
                _row("ord", "/vol/lib/Music/ordinary.flac", "Deep House"),
            ],
            probe=probe,
        )
    }
    for content_id in ("sep", "div", "hyp"):
        assert found[content_id].readability is Readability.LEFT_ALONE, content_id
        assert found[content_id].disposition is Disposition.EXCLUDED, content_id
    assert str(Readability.LEFT_ALONE) == "left-alone"
    assert found["none"].disposition is Disposition.NEEDS_GENRE
    assert found["ord"].disposition is Disposition.ROUTE
    assert probed == [Path("/vol/lib/Music/no-genre.flac"), Path("/vol/lib/Music/ordinary.flac")]


def test_a_walk_that_files_nothing_reads_a_separator_as_it_always_has():
    """The tag verbs' walk is not confined to the root and files nothing (U956)."""
    (track,) = _scan(
        [_row("sep", f"{TOOLS}/separator-a.flac", HYPHENS)], confine_to_root=False
    )
    assert track.readability is Readability.READABLE


def test_the_plan_names_each_row_it_leaves_alone_and_files_none():
    plan = _plan(
        [
            _row("sep", f"{TOOLS}/separator-a.flac", HYPHENS),
            _row("hyp", "/vol/lib/Music/hyphens.flac", HYPHENS),
            *(_row(*one) for one in PINNED_ROWS),
        ]
    )
    document = adopt_plan.to_json(plan)
    assert {entry.content_id for entry in plan.applicable()} == {"c-1", "c-3"}
    assert plan.counts()["left-alone"] == 2
    assert document["left_alone"] == [
        {"content_id": "sep", "location": f"{TOOLS}/separator-a.flac",
         "path": f"{TOOLS}/separator-a.flac"},
        {"content_id": "hyp", "location": "/vol/lib/Music/hyphens.flac",
         "path": "/vol/lib/Music/hyphens.flac"},
    ]


def test_a_plan_with_no_row_left_alone_keeps_its_digest():
    rows = [_row(*one) for one in PINNED_ROWS]
    assert _plan(rows).digest() == PINNED_DIGEST
    assert _plan(rows, tools=None).digest() == PINNED_DIGEST
    assert adopt_plan.to_json(_plan(rows))["left_alone"] == []


def test_a_plan_digests_anew_over_the_row_it_leaves_alone():
    """The same count over another row is another screen, so another digest."""
    base = [_row(*one) for one in PINNED_ROWS]
    one = _plan([*base, _row("sep", f"{TOOLS}/separator-a.flac", HYPHENS)])
    other = _plan([*base, _row("sep", f"{TOOLS}/separator-b.flac", HYPHENS)])
    assert one.digest() != PINNED_DIGEST
    assert one.counts() == other.counts()
    assert one.digest() != other.digest()


def test_the_landing_predicts_a_separator_as_the_plan_carries_it():
    """The landing's filing files only when every row is as predicted (U165)."""
    target = f"{TOOLS}/separator-a.flac"
    (entry,) = _plan([_row("sep", target, HYPHENS)]).entries
    for path, tools in ((target, TOOLS), ("/vol/lib/Music/INBOX/separator-a.flac", None)):
        predicted = adopt_plan.predicted_place(
            DECLARED, HYPHENS, None, vox=False, path=path, tools=tools
        )
        assert predicted == adopt_plan.Predicted.of(entry)
        assert predicted.disposition is Disposition.EXCLUDED
    divider = adopt_plan.predicted_place(
        DECLARED, "Deep House", 6, vox=False, path=f"{TOOLS}/divider.flac", tools=TOOLS
    )
    assert divider.disposition is Disposition.EXCLUDED
    assert adopt_plan.predicted_place(DECLARED, "", None, vox=False).disposition is (
        Disposition.NEEDS_GENRE
    )


# ── Nothing already filed is removed ──


def test_a_mirror_refile_of_a_separator_keeps_every_place_it_holds(monkeypatch):
    """A separator filed before this card stays where it is when the account moves it."""
    tree = mirror_edits.Tree(
        playlists={FALLBACK: "p-unsorted"}, names={"p-unsorted": FALLBACK}
    )
    monkeypatch.setattr(mirror_edits, "_live_in", lambda _db, _cid: frozenset({"p-unsorted"}))
    moved = rebuild.Truth(location="/vol/lib/Music/separator-a.flac", genre=HYPHENS, energy=4)
    found = mirror_edits._refile(
        None, DECLARED, tree, mirror_edits._routed(DECLARED), "c-9", moved, None, None
    )
    assert found["leave"] == () and found["join"] == ()


# ── The adoption gate, driven ──


@pytest.fixture
def separated(library, monkeypatch):
    """A cut over library holding one ordinary track, a separator in the tools
    folder, a hyphen genre track beside the ordinary one, and a divider in the
    tools folder whose genre adoption would file."""
    resolved = _configured(library)
    config.save(resolved)
    config.reset_cache()
    adopt_fixtures.build(
        resolved,
        (
            adopt_fixtures.Track("r-one", "ordinary.flac", "Deep House"),
            adopt_fixtures.Track("s-sep", "Tools/separator-false-start.flac", HYPHENS),
            adopt_fixtures.Track("s-hyp", "hyphen-genre.flac", HYPHENS),
            # The tools half alone: a genre adoption files, in the tools folder.
            adopt_fixtures.Track("s-div", "Tools/divider.flac", "Deep House"),
        ),
    )
    collection.reset_cache()
    monkeypatch.setattr(
        preflight, "default_identity_provider", lambda: lambda _path: resolved.library.volume_id
    )
    monkeypatch.setattr(preflight, "local_mount_points", lambda: ())
    session.record_acknowledgment(resolved, terminal=lambda: True)
    _cut_over(resolved)
    return resolved


def test_the_adoption_gate_names_what_it_leaves_alone_and_the_apply_files_none(separated):
    code, refused = drive(APPLY)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    shown = refused["cause"]["detail"]["shown"]
    music = Path(separated.library.root) / "Music"
    assert [(row["content_id"], row["path"]) for row in shown["left_alone"]] == [
        ("s-sep", str(music / "Tools" / "separator-false-start.flac")),
        ("s-hyp", str(music / "hyphen-genre.flac")),
        ("s-div", str(music / "Tools" / "divider.flac")),
    ]
    assert shown["counts"]["left-alone"] == 3
    assert {item["content_id"] for item in shown["items"]} == {"r-one"}

    _run_id, job_id = approve_and_queue(APPLY, GATE)
    code, resumed = drive(_resume(job_id))
    assert code == int(ExitCode.OK), resumed
    members = {member for rows in _memberships(separated).values() for member in rows}
    assert "r-one" in members
    assert not members & {"s-sep", "s-hyp", "s-div"}
