"""``crate analyze adopt --library``: every active row of the collection in scope (U1018).

The library scope plans, gates, writes, records and restores as a pass does;
these tests drive it over a library of landed rows no landing scope reaches any
more, beside rows rekordbox has not analysed, and read what the plan names.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from types import SimpleNamespace

import mutagen
import pytest

from cratekit.analysis import head_adopt as ha
from cratekit.analysis import head_adopt_cli
from cratekit.core import locations, session
from cratekit.core.exit_codes import ExitCode
from cratekit.core.naming import NameTemplate
from cratekit.intake import native
from cratekit.intake import rekordbox_check as rc
from tests.cli_drive import drive
from tests.test_analyze_adopt import (
    AFTER,
    BARE,
    LANDED,
    STAMPED,
    VERB,
    _bare_and_visited,
    _changed_columns,
    _content,
    _land_bare,
    _landed_and_visited,
    _query,
    _surfaces,
    _two_acts,
    _visit,
    plan_handle,
)
from tests.test_analyze_adopt import _field_policies as _field_policies  # noqa: PLC0414
from tests.test_analyze_adopt import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_analyze_adopt import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_analyze_adopt import full_machine as full_machine  # noqa: PLC0414
from tests.test_analyze_adopt import library as library  # noqa: PLC0414
from tests.test_analyze_adopt import native_library as native_library  # noqa: PLC0414
from tests.test_analyze_adopt import offline as offline  # noqa: PLC0414
from tests.test_analyze_adopt import pinned_day as pinned_day  # noqa: PLC0414
from tests.test_analyze_adopt import silence as silence  # noqa: PLC0414
from tests.test_no_beatgrid_ever import FORBIDDEN_TAG_KEYS
from tests.test_restore_tags import _restore

LIBRARY = [*VERB, "--library"]
TEMPLATE = NameTemplate.lossy("[MP3]")


def _empty_analyze(cfg, root_id: str) -> None:
    """Take every row out of INBOX / Analyze, as the clear after a visit does, so no
    landing scope but a named one reaches them."""
    ((analyze,),) = _query(
        cfg, "SELECT ID FROM djmdPlaylist WHERE Name = ? AND ParentID = ?", native.ANALYZE, root_id
    )
    with sqlite3.connect(cfg.library.db_path) as conn:
        conn.execute(
            "UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE PlaylistID = ?", (analyze,)
        )
    conn.close()


@pytest.fixture
def audited(native_library, silence):
    """Two landings analysed and cleared from INBOX / Analyze, one of their rows
    never analysed: the library a title audit reads."""
    cfg, root_id = native_library
    _landed_and_visited(cfg, silence)
    _bare_and_visited(cfg, silence)
    _visit(cfg, "Hotel", scale=None, bpm=None, analysed=False)
    _empty_analyze(cfg, root_id)
    return cfg


def _by_stem(plan: ha.AdoptPlan) -> dict[str, ha.Item]:
    stems = [*LANDED, *BARE]
    found: dict[str, ha.Item] = {}
    for item in plan.items:
        for stem in stems:
            if item.title.endswith(stem):
                found[stem] = item
    return found


def test_the_library_scope_reaches_rows_no_landing_scope_does(audited):
    cfg = audited
    with plan_handle(cfg) as default:
        assert (default.scope.kind, default.items) == (rc.SCOPE_ANALYZE, ())

    with plan_handle(cfg, library=True) as plan:
        assert plan.scope.kind == rc.SCOPE_LIBRARY
        items = _by_stem(plan)
    # A FAR KEY AND A TEMPO TWO BEATS OFF ARE ADOPTED, A HEADLESS ROW STAMPED.
    assert (items["Alpha"].action, items["Alpha"].new_title) == (ha.ADOPT, AFTER["Alpha"])
    assert (items["Echo"].action, items["Echo"].new_title) == (ha.ADOPT, AFTER["Echo"])
    assert (items["Sierra"].action, items["Sierra"].new_title) == (ha.STAMPED, STAMPED["Sierra"])
    # AN AGREEING HEAD IS UNTOUCHED, AN UNANALYSED ROW LEFT WITH ITS REASON.
    assert items["Charlie"].action == ha.AGREE
    assert items["Charlie"].new_title == items["Charlie"].title
    assert (items["Hotel"].action, items["Hotel"].reason) == (ha.LEAVE_ACTION, ha.NOT_ANALYSED)
    # EVERY ACTIVE ROW IS IN SCOPE, THE BACK CATALOGUE INCLUDED.
    ((active,),) = _query(cfg, "SELECT COUNT(*) FROM djmdContent WHERE rb_local_deleted = 0")
    assert plan.rows == active


def test_the_plan_counts_what_each_action_changes_before_the_gate(audited):
    cfg = audited
    code, refused = drive(LIBRARY)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    shown = refused["cause"]["detail"]["shown"]
    changes = shown["changes"]
    with plan_handle(cfg, library=True) as plan:
        writes = plan.writes
    assert changes["stamped"] == sum(1 for item in writes if item.action == ha.STAMPED) == 4
    # Alpha, Bravo and Golf take another key; Echo and Golf another tempo.
    assert (changes["key_changed"], changes["tempo_changed"]) == (3, 2)
    assert changes["left"][ha.NOT_ANALYSED] >= 1
    assert sum(changes["left"].values()) == sum(1 for item in plan.items if item.reason)
    assert 0 not in changes["left"].values()
    assert changes["file_only"] == 0
    assert shown["scope"] == plan.scope.name == "every active row of the collection"
    # THE ANSWER CARRIES THE SAME COUNTS where the guide names them.
    code, acted, _again = _two_acts(LIBRARY)
    assert code == int(ExitCode.OK), acted
    assert acted["data"]["totals"]["changes"] == changes


def test_library_with_pass_or_session_refuses(audited, capsys):
    """On a configured machine, where the library alone reaches the gate (review round one)."""
    code, alone = drive(LIBRARY)
    assert code == int(ExitCode.DECISION_REQUIRED), alone
    for named in (["--pass", "p"], ["--session", "s"]):
        code, envelope = drive([*LIBRARY, *named])
        # ARGPARSE'S USAGE EXIT, before any config is read or any gate asked.
        assert (code, envelope) == (2, {})
        assert "not allowed with argument" in capsys.readouterr().err


def test_the_apply_writes_titles_alone_and_a_restore_puts_every_one_back(audited):
    cfg = audited
    stems = [*LANDED, *BARE]
    before_rows = _content(cfg)
    before = {stem: _surfaces(cfg, stem)[:3] for stem in stems}

    code, acted, refused = _two_acts(LIBRARY)

    assert code == int(ExitCode.OK), acted
    assert refused["cause"]["detail"]["gate"] == head_adopt_cli.CONFIRM_GATE
    assert _surfaces(cfg, "Golf")[:3] == ("09A - 98 - Golf", "09A - 98 - Golf", "09A")
    assert _surfaces(cfg, "Sierra")[:3] == (STAMPED["Sierra"], STAMPED["Sierra"], "06A")
    # THE TITLE AND NO OTHER COLUMN: never the key, the BPM column or a grid.
    moved = _changed_columns(before_rows, _content(cfg))
    assert moved and set().union(*moved.values()) == {"Title"}
    for stem in stems:
        handle = mutagen.File(_file_of(cfg, stem))
        keys = {str(key).lower() for key in (handle.tags or {}).keys()}
        assert not keys & {name.lower() for name in FORBIDDEN_TAG_KEYS}, (stem, keys)
    (record,) = [r for r in session.records(cfg) if r.workflow == ha.WORKFLOW]

    envelope = _restore(record.session_id)

    assert envelope["outcome"] == "ok"
    assert {stem: _surfaces(cfg, stem)[:3] for stem in stems} == before


def _file_of(cfg, stem: str) -> Path:
    from tests.test_analyze_adopt import _file

    return _file(cfg, stem)


def test_the_digest_is_bound_to_the_library_scope_and_stable(audited):
    cfg = audited
    with plan_handle(cfg, library=True) as one, plan_handle(cfg, library=True) as two:
        assert one.digest == two.digest
    assert one.scope.kind == rc.SCOPE_LIBRARY == "library"
    # THE COUNTS ARE OUT OF THE DIGEST, which the items already bind.
    from dataclasses import replace

    assert replace(one, changes={"stamped": 99}).digest == one.digest
    code, refused = drive(LIBRARY)
    assert refused["cause"]["detail"]["shown"]["digest"] == one.digest


#: Titles a landing files whose head this engine cannot read (R-1986, R-1989).
UNREAD = {
    "Whiskey": "13A - 124 - Whiskey",
    "Xray": "Type-2B-10 Xray",
    "Yankee": "Yankee-2B-10",
}


def test_a_head_the_engine_cannot_read_is_left_with_its_reason(native_library, silence):
    cfg, root_id = native_library
    _land_bare(cfg, silence, "2026-12-01_unread", UNREAD)
    for title in UNREAD.values():
        # Found by its whole title, which the landing keeps.
        _visit(cfg, title, scale="6A", bpm=12400)
    _empty_analyze(cfg, root_id)

    with plan_handle(cfg, library=True) as plan:
        reasons = {
            stem: item.reason
            for item in plan.items
            for stem in UNREAD
            if stem in item.title
        }
    assert reasons["Whiskey"] == ha.HEAD_UNREAD
    assert reasons["Yankee"] == ha.HEAD_AT_END
    # A head-like run inside the body is body, so that title is stamped.
    assert reasons["Xray"] == ""


# The scope and the plan's own rules, on rows in hand.


class _Db:
    def __init__(self, rows):
        self.rows = rows

    def get_content(self):
        return list(self.rows)


def _row(content_id, *, removed=0):
    return SimpleNamespace(
        ID=content_id, Title="t", rb_local_deleted=removed, Analysed=105,
        AnalysisDataPath="/p",
    )


def test_an_empty_library_scope_says_why():
    scope = rc.library_scope(_Db([_row("1", removed=1)]))
    assert scope.content_ids == ()
    assert scope.passed_over == ("the collection holds no active row",)


def test_rows_the_library_could_not_read_are_said_apart_from_an_empty_scope():
    scope = rc.library_scope(_Db([_row("1"), _row(b"2")]))
    plan = ha.AdoptPlan(
        scope=scope, items=(ha.Item("1", ha.AGREE),), counts=dict.fromkeys(ha.OUTCOMES, 0),
        notes=dict.fromkeys(ha.NOTES, 0),
    )
    (said,) = head_adopt_cli._unread(plan)
    assert said["code"] == head_adopt_cli.ROWS_UNREAD
    assert said["message"].endswith("so they are not in this plan")


def test_a_row_whose_id_is_bytes_is_counted_as_passed_over():
    scope = rc.library_scope(_Db([_row("1"), _row(b"2")]))
    assert scope.content_ids == ("1",)
    (said,) = scope.passed_over
    assert said.startswith("1 collection row(s) whose ID is stored as bytes")


def test_the_empty_library_scope_is_said_on_the_answer():
    plan = ha.AdoptPlan(
        scope=rc.library_scope(_Db([])), items=(), counts=dict.fromkeys(ha.OUTCOMES, 0),
        notes=dict.fromkeys(ha.NOTES, 0),
    )
    (said,) = head_adopt_cli._unread(plan)
    assert said["code"] == head_adopt_cli.SCOPE_EMPTY
    assert said["message"] == "the collection holds no active row, so no row was planned"


@pytest.mark.parametrize(
    ("title", "reason"),
    [
        pytest.param("13A - 124 - Alpha", ha.HEAD_UNREAD, id="off-the-wheel"),
        pytest.param("06A - 124", ha.HEAD_UNREAD, id="a-head-alone"),
        pytest.param("[MP3] 8A - 125 - Alpha", ha.HEAD_UNREAD, id="behind-the-marker"),
        pytest.param("Sierra", "", id="plain"),
        pytest.param("124 - Victor", "", id="a-tempo-led-body"),
        pytest.param("1A - Uniform", "", id="a-key-led-body"),
        # Only the spaced, upper case form the engine writes (review round one).
        pytest.param("1b-52 - Romeo", "", id="unspaced-lower"),
        pytest.param("8a - 125 - Alpha", "", id="lower-case-letter"),
        pytest.param("2A - 3 - Alpha", "", id="a-one-digit-tempo"),
        pytest.param("123A - 124 - Alpha", "", id="three-key-digits"),
        pytest.param("8A - 1250 - Alpha", "", id="four-tempo-digits"),
        # A head at the end is the refusal's to name, never a reason to skip the stamp.
        pytest.param("Type-2B-10", "", id="ends-like-a-head"),
        pytest.param(" 13A - 124 - Alpha", "", id="a-leading-blank"),
        pytest.param("13A-124 - Alpha", "", id="unspaced-upper"),
    ],
)
def test_a_title_s_unread_head_is_named(title, reason):
    assert ha.unread_head(title, template=TEMPLATE) == reason


@pytest.mark.parametrize(
    ("title", "reason"),
    [
        pytest.param("Type-2B-10", ha.HEAD_AT_END, id="ends-like-a-head"),
        pytest.param("Area 51 - 9B - 140", ha.HEAD_AT_END, id="spaced-end"),
        pytest.param("Oscar Take-3a-12", ha.HEAD_AT_END, id="lower-case-end"),
        pytest.param("[MP3]", ha.NO_HEAD, id="a-marker-alone"),
        pytest.param("Track 9B", ha.NO_HEAD, id="a-key-alone"),
    ],
)
def test_a_refused_stamp_is_named_by_its_cause(title, reason):
    assert ha.refused_stamp(title, template=TEMPLATE) == reason


def test_a_title_ending_like_a_head_that_the_stamp_takes_is_stamped():
    """The trailing shape only names a refusal, never decides one: a key off the
    wheel at the end is stamped as before the card."""
    from cratekit.core.naming import stamp_head

    assert stamp_head("Track - 13A - 124", key="06A", bpm=124, template=TEMPLATE)


def test_a_file_a_prefix_rule_puts_outside_the_root_is_left(tmp_path):
    root = tmp_path / "library"
    elsewhere = tmp_path / "elsewhere"
    for folder in (root, elsewhere):
        folder.mkdir()
    (elsewhere / "a.flac").write_bytes(b"x")
    (root / "b.flac").write_bytes(b"x")
    cfg = SimpleNamespace(library=SimpleNamespace(root=root))
    rules = locations.prefix_rules([("/Old/Out", str(elsewhere)), ("/Old/In", str(root))])

    out = ha._resolved(cfg, SimpleNamespace(FolderPath="/Old/Out/a.flac"), rules)
    inside = ha._resolved(cfg, SimpleNamespace(FolderPath="/Old/In/b.flac"), rules)

    assert out == (elsewhere / "a.flac", ha.OUTSIDE_ROOT)
    assert inside == (root / "b.flac", "")


def test_a_path_that_climbs_out_of_the_root_is_left(tmp_path):
    root = tmp_path / "library"
    root.mkdir()
    (tmp_path / "Sampler").mkdir()
    (tmp_path / "Sampler" / "a.flac").write_bytes(b"x")
    cfg = SimpleNamespace(library=SimpleNamespace(root=root))

    found = ha._resolved(cfg, SimpleNamespace(FolderPath=f"{root}/../Sampler/a.flac"), ())

    assert found[1] == ha.OUTSIDE_ROOT


def test_a_rule_onto_a_link_to_the_root_is_inside(tmp_path):
    """Adoption's own test reads a root reached by a link as the root (review round one)."""
    root = tmp_path / "library"
    root.mkdir()
    (root / "a.flac").write_bytes(b"x")
    link = tmp_path / "link"
    link.symlink_to(root)
    cfg = SimpleNamespace(library=SimpleNamespace(root=root))
    rules = locations.prefix_rules([("/Old/Drive", str(link))])

    found = ha._resolved(cfg, SimpleNamespace(FolderPath="/Old/Drive/a.flac"), rules)

    assert found == (link / "a.flac", "")


def test_the_template_says_where_a_head_it_cannot_read_sits():
    """The one parser's home answers the shape, so no module carries its own (U1018)."""
    assert TEMPLATE.unread_head("13A - 124 - Alpha") == "front"
    assert TEMPLATE.unread_head("Type-2B-10") == "end"
    assert TEMPLATE.unread_head("06A - 124 - Alpha") == "front"
    assert TEMPLATE.unread_head("Alpha") == ""
