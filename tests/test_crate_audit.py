"""U1017: ``crate audit titles`` and ``crate audit vocals`` sort the whole collection.

The pure sorts on values built here, and both verbs through the real dispatcher
on the ``test_paths_resolved`` bench: a disposable database, real tagged files,
and every open spied on. The bench's database holds two rows with no path of
its own, counted as unresolved in every summary below.
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

import pytest

from cratekit.analysis import title_audit as ta
from cratekit.core import locations, rb_writer, tags
from cratekit.core.exit_codes import ExitCode
from cratekit.core.naming import NameTemplate
from cratekit.vocals import audit as va
from cratekit.write import metadata_cli, vox_tag
from tests.cli_drive import drive
from tests.test_paths_resolved import bench as bench  # noqa: PLC0414
from tests.test_paths_resolved import silence as silence  # noqa: PLC0414

PLAIN = NameTemplate.lossy("[MP3]")
CUT = metadata_cli.DEFAULT_VOCAL_THRESHOLD

#: The bench's own two rows, which record no path.
BENCH_ROWS = 2


# ── The title sort, pure ────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("title", "key", "tempo", "expected"),
    [
        ("08A - 124 - Alpha", "08A", 124, ta.AGREES),
        ("8A - 125 - Alpha", "08A", 124, ta.AGREES),  # unpadded, one beat off
        ("08A - 126 - Alpha", "08A", 124, ta.DIFFERS),  # two beats off
        ("09A - 124 - Alpha", "08A", 124, ta.DIFFERS),
        ("08A - 124 - Alpha", None, 124, ta.AGREES),  # analysed with no key
        ("09A - 124 - Alpha", None, 124, ta.AGREES),
        ("08A - 124 - Alpha", "09A", None, ta.DIFFERS),
        ("Alpha", "08A", 124, ta.NO_HEAD),
        ("Alpha", None, 124, ta.NO_HEAD),
        ("Alpha", None, None, ta.NO_HEAD_UNANALYSED),
        ("08A - 124 - Alpha", None, None, ta.UNCHECKED),
    ],
)
def test_a_title_is_sorted_by_adopt_s_own_agreement(title, key, tempo, expected):
    assert ta.classify(title, key=key, tempo=tempo, template=PLAIN) == expected


@pytest.mark.parametrize(
    ("title", "tag", "expected"),
    [
        ("Alpha", "08A - 124 - Alpha", ta.TAG_DIFFERS),  # the tag carries a head the title lacks
        ("08A - 124 - Alpha", "Alpha", ta.TAG_DIFFERS),
        ("08A - 124 - Alpha", "09A - 124 - Alpha", ta.TAG_DIFFERS),
        ("08A - 124 - Alpha", "8A - 124 - Alpha", ta.AGREES),  # one head, two spellings
        ("Alpha", "Alpha", ta.NO_HEAD),
    ],
)
def test_a_title_tag_that_disagrees_about_the_head_is_its_own_kind(title, tag, expected):
    assert ta.classify(title, key="08A", tempo=124, template=PLAIN, tag_title=tag) == expected


@pytest.mark.parametrize(
    "title",
    ["13A - 124 - Alpha", "06A - 124", "[MP3] 8A - 125 - Alpha", "Type-2B-10", "Alpha - 8A - 124"],
)
def test_a_near_head_the_parser_does_not_read_as_leading_is_no_head_and_named(title):
    assert ta.classify(title, key="08A", tempo=124, template=PLAIN) == ta.NO_HEAD
    assert ta.near_head(title)


@pytest.mark.parametrize("title", ["Alpha", "Area Fifty", "Mix 2 - Remastered"])
def test_a_plain_title_is_not_a_near_head(title):
    assert not ta.near_head(title)


# ── The vocal sort, pure ────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("level", "tagged", "hand", "resolved", "expected"),
    [
        (80, True, None, True, va.AGREES),
        (2, False, None, True, va.AGREES),
        (80, False, None, True, va.UNTAGGED_VOCAL),
        (2, True, None, True, va.TAGGED_UNDER_CUT),
        (None, False, None, True, va.NO_LEVEL),
        (None, True, None, True, va.NO_LEVEL),
        (None, False, None, False, va.UNRESOLVED),
        (80, True, "no", True, va.HAND_DIFFERS),  # a hand No on a tagged row
        (2, False, "yes", True, va.HAND_DIFFERS),  # a hand Yes under the cut, untagged
        (2, True, "yes", True, va.AGREES),  # a hand Yes the tag honours
        (80, False, "no", True, va.AGREES),
        (None, True, "yes", False, va.AGREES),  # a person decided; no file needed
        (80, False, "maybe", True, va.UNTAGGED_VOCAL),  # any other value is no answer
    ],
)
def test_a_row_is_sorted_by_the_tagger_s_own_answer(level, tagged, hand, resolved, expected):
    assert va.classify(level=level, tagged=tagged, hand=hand, resolved=resolved, cut=CUT) == expected


# ── The verbs, driven ───────────────────────────────────────────────────────


def _add(bench, silence, rows: list[dict]) -> dict[str, str]:
    """Add each row, its file and its keys; returns content id by name.

    A row is ``name``, ``title``, and optional ``tag`` (the file's title tag),
    ``key`` (a scale name), ``bpm`` (hundredths), ``vox`` (the file's level),
    ``mytag`` (carries vox) and ``path`` (False records no path).
    """
    from pyrekordbox.db6 import tables
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from tests.test_rb_writer_db import _row

    engine = create_engine(f"sqlite:///{bench.db_path}")
    ids: dict[str, str] = {}
    with Session(engine) as db_session:
        scales = sorted({row["key"] for row in rows if row.get("key")})
        key_ids = {scale: str(200 + index) for index, scale in enumerate(scales)}
        for scale, key_id in key_ids.items():
            db_session.add(_row(tables.DjmdKey, ID=key_id, ScaleName=scale, Seq=int(key_id)))
        for next_id, row in enumerate(rows, start=100):
            audio = bench.music / f"{row['name']}.flac"
            shutil.copy2(silence, audio)
            written = {"title": row.get("tag", row["title"])}
            if row.get("vox") is not None:
                written["voxlevel"] = row["vox"]
            assert tags.write_tags(audio, written)
            values = dict(
                ID=str(next_id), Title=row["title"], rb_local_deleted=0,
                FolderPath=locations.location_url(audio) if row.get("path", True) else None,
            )
            if row.get("key"):
                values["KeyID"] = key_ids[row["key"]]
            if row.get("bpm"):
                values["BPM"] = row["bpm"]
            db_session.add(_row(tables.DjmdContent, **values))
            ids[row["name"]] = str(next_id)
        db_session.commit()
    engine.dispose()
    tagged = [ids[row["name"]] for row in rows if row.get("mytag")]
    if tagged:
        db = rb_writer.open_db(bench.db_path, unlock=False, cfg=bench.cfg)
        try:
            value = rb_writer.ensure_my_tag_value(db, vox_tag.CATEGORY, vox_tag.VALUE_VOX)
            for content_id in tagged:
                rb_writer.add_my_tag(db, value, content_id)
            db.session.commit()
        finally:
            rb_writer.close_db(db)
    return ids


def _digests(bench) -> dict[str, str]:
    """The database's and every file's digest, to prove a run wrote nothing."""
    found = {"db": hashlib.sha256(bench.db_path.read_bytes()).hexdigest()}
    for path in sorted(bench.music.iterdir()):
        found[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return found


def _listed(envelope: dict) -> dict[str, str]:
    """Each listed row's kind, by content id."""
    return {
        check["key"].split(".", 1)[1]: check["key"].split(".", 1)[0]
        for check in envelope["data"]["checks"]
        if check["status"] == "fail"
    }


TITLE_ROWS = [
    dict(name="agrees", title="08A - 124 - Agrees", key="8A", bpm=12410),
    dict(name="differs", title="09A - 124 - Differs", key="8A", bpm=12410),
    dict(name="nohead", title="No Head", key="8A", bpm=12410),
    dict(name="nokey", title="No Key", bpm=12410),  # analysed by rekordbox, no key
    dict(name="unanalysed", title="Unanalysed"),
    dict(name="taghead", title="Tag Head", tag="08A - 124 - Tag Head", key="8A", bpm=12410),
    dict(name="near", title="13A - 124 - Near", key="8A", bpm=12410),
    dict(name="unchecked", title="08A - 124 - Unchecked"),
]


def test_every_title_kind_is_sorted_listed_and_counted_and_nothing_is_written(bench, silence):
    ids = _add(bench, silence, TITLE_ROWS)
    before = _digests(bench)

    code, envelope = drive(["audit", "titles"])

    assert code == int(ExitCode.OK), envelope
    assert _digests(bench) == before
    assert _listed(envelope) == {
        ids["taghead"]: ta.TAG_DIFFERS,
        ids["differs"]: ta.DIFFERS,
        ids["nohead"]: ta.NO_HEAD,
        ids["nokey"]: ta.NO_HEAD,
        ids["near"]: ta.NO_HEAD,
        ids["unanalysed"]: ta.NO_HEAD_UNANALYSED,
        "1": ta.NO_HEAD_UNANALYSED,
        "2": ta.NO_HEAD_UNANALYSED,
    }
    summary = envelope["data"]["summary"]
    assert summary["kinds"] == {
        ta.AGREES: 1, ta.DIFFERS: 1, ta.NO_HEAD: 3, ta.NO_HEAD_UNANALYSED: 3,
        ta.TAG_DIFFERS: 1, ta.UNCHECKED: 1,
    }
    assert (summary["rows"], summary["to_act_on"], summary["listed"]) == (10, 8, 8)
    assert (summary["active"], summary["unresolved"]) == (10, BENCH_ROWS)
    details = {check["key"]: check["detail"] for check in envelope["data"]["checks"]}
    assert "does not read as leading" in details[f"no-head.{ids['near']}"]
    assert "does not read as leading" not in details[f"no-head.{ids['nohead']}"]
    assert "not found" in details["no-head-unanalysed.1"]


def test_a_limit_of_zero_lists_nothing_and_still_counts_everything(bench, silence):
    _add(bench, silence, TITLE_ROWS)

    code, envelope = drive(["audit", "titles", "--limit", "0"])

    assert code == int(ExitCode.OK), envelope
    checks = envelope["data"]["checks"]
    assert [check["key"] for check in checks] == ["titles.truncated"]
    assert "0 of 8" in checks[0]["detail"]
    summary = envelope["data"]["summary"]
    assert (summary["to_act_on"], summary["listed"]) == (8, 0)
    assert sum(summary["kinds"].values()) == 10


VOCAL_ROWS = [
    dict(name="agrees", title="Agrees", vox=80, mytag=True),
    dict(name="plain", title="Plain", vox=2),
    dict(name="untagged", title="Untagged", vox=80),
    dict(name="under", title="Under", vox=2, mytag=True),
    dict(name="nolevel", title="No Level"),
    dict(name="handno", title="Hand No", vox=80, mytag=True),
    dict(name="handyes", title="Hand Yes", vox=2),
    dict(name="gone", title="Gone", vox=80, path=False),
]


def test_every_vocal_kind_is_sorted_listed_and_counted_and_nothing_is_written(
    bench, silence, monkeypatch
):
    ids = _add(bench, silence, VOCAL_ROWS)
    answers = {ids["handno"]: "no", ids["handyes"]: "yes"}
    monkeypatch.setattr(va.mytags, "hand_answers", lambda cfg, db: answers)
    before = _digests(bench)

    code, envelope = drive(["audit", "vocals"])

    assert code == int(ExitCode.OK), envelope
    assert _digests(bench) == before
    assert _listed(envelope) == {
        ids["handno"]: va.HAND_DIFFERS,
        ids["handyes"]: va.HAND_DIFFERS,
        ids["untagged"]: va.UNTAGGED_VOCAL,
        ids["under"]: va.TAGGED_UNDER_CUT,
        ids["nolevel"]: va.NO_LEVEL,
        ids["gone"]: va.UNRESOLVED,
        "1": va.UNRESOLVED,
        "2": va.UNRESOLVED,
    }
    summary = envelope["data"]["summary"]
    assert summary["kinds"] == {
        va.AGREES: 2, va.UNTAGGED_VOCAL: 1, va.TAGGED_UNDER_CUT: 1, va.NO_LEVEL: 1,
        va.HAND_DIFFERS: 2, va.UNRESOLVED: 3,
    }
    assert summary["cut"] == CUT
    assert (summary["rows"], summary["to_act_on"]) == (10, 8)


def test_the_vocal_audit_and_the_tagger_never_disagree_about_a_row(bench, silence, monkeypatch):
    """Every row the audit calls untagged is one ``mytags-vocals`` plans to tag."""
    ids = _add(bench, silence, VOCAL_ROWS)
    monkeypatch.setattr(va.mytags, "hand_answers", lambda cfg, db: {})

    _, audited = drive(["audit", "vocals"])
    _, planned = drive(["metadata", "mytags-vocals"])

    untagged = {key for key, kind in _listed(audited).items() if kind == va.UNTAGGED_VOCAL}
    wants = {str(item["content_id"]) for item in planned["data"]["items"]}
    assert untagged == {ids["untagged"]}
    assert untagged <= wants


@pytest.mark.parametrize("verb", ["titles", "vocals"])
def test_a_majority_of_unmapped_rows_refuses_with_the_tagger_s_cause(bench, silence, verb):
    bench.add_rows(old=10, silence=silence)

    code, envelope = drive(["audit", verb])

    assert code == int(ExitCode.PRECONDITION), envelope
    assert envelope["cause"]["reason"] == metadata_cli.PATHS_MAJORITY_UNRESOLVED
    assert envelope["data"]["checks"] == []
    assert envelope["data"]["summary"]["unmapped"] == 10


@pytest.mark.parametrize("verb", ["titles", "vocals"])
def test_rekordbox_running_refuses_and_the_live_database_is_never_opened(
    bench, silence, monkeypatch, verb
):
    _add(bench, silence, TITLE_ROWS[:1])
    opened: list[Path] = []
    real = rb_writer.open_db

    def spy(path=None, **kwargs):
        opened.append(Path(path) if path is not None else Path("<configured>"))
        return real(path, **kwargs)

    monkeypatch.setattr(rb_writer, "open_db", spy)
    code, envelope = drive(["audit", verb])
    assert code == int(ExitCode.OK), envelope
    assert opened and bench.db_path not in opened
    assert all(path.parent.name.startswith("cratekit-copy-") for path in opened)

    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: True)
    code, envelope = drive(["audit", verb])
    assert code != int(ExitCode.OK), envelope
    assert envelope["outcome"] == "failed"
