"""R-3149: a label verb keeps and prints no account identifier from a provider's error.

One test per place a label verb takes an error's words outside a cause. Every
address and identifier is made up, and nothing reaches a provider.
"""

from __future__ import annotations

import json
from pathlib import Path

from cratekit.core import review
from cratekit.label import gate, tidal_catalogue
from tests import test_label_approved as approved
from tests import test_label_sync as synced
from tests import test_label_tidal_catalogue as listed
from tests.cli_drive import drive
from tests.test_label_approved import cfg as cfg  # noqa: PLC0414 - the fixture, re-exported
from tests.test_label_approved import library as library  # noqa: PLC0414 - the same
from tests.test_label_sync import installed as installed  # noqa: PLC0414 - the same
from tests.test_refused_stream_text import IDENTIFIER, SIGNED, STREAM, _http


def _down() -> Exception:
    return _http(SIGNED, 500, "Oops")


def _kept(root: Path) -> list[str]:
    """Every file under ``root`` that holds the identifier."""
    return [
        str(path.relative_to(root)) for path in sorted(root.rglob("*"))
        if path.is_file() and IDENTIFIER.encode() in path.read_bytes()
    ]


def _raises(*_args, **_kwargs):
    raise _down()


def test_tracks_the_gate_could_not_read_are_told_and_kept_without_it(
    installed, monkeypatch, tmp_path
):
    fake = synced.three_new(monkeypatch)
    monkeypatch.setattr(fake, "release_tracks", _raises)
    _code, envelope = drive(["label", "sync", "--next"])
    said = json.dumps(envelope)
    assert f"500 Server Error: Oops for url: {STREAM})" in said and IDENTIFIER not in said
    _code, envelope = drive(["label", "sync", "--label", synced.LABEL, "--answer", "all"])
    assert IDENTIFIER not in json.dumps(envelope)
    assert _kept(tmp_path) == []


def test_a_label_whose_listing_failed_is_skipped_without_it(installed, monkeypatch, tmp_path):
    fake = synced.alpha_beta(monkeypatch, {"alpha-works": [("a-r1", "2026", 2)]})
    monkeypatch.setattr(fake, "artist_for", _raises)
    _code, envelope = drive(["label", "sync", "--next"])
    said = json.dumps(envelope)
    assert "could not be listed" in said and STREAM in said and IDENTIFIER not in said
    assert _kept(tmp_path) == []


def test_an_approved_release_that_could_not_be_read_is_named_without_it(cfg, monkeypatch):
    approved.accepted(cfg, "r-down")
    approved.accepted(cfg, "r-1")
    outage = approved.Failing(
        releases={"r-1": approved.two_track_release()}, failing={"r-down"}, error=_down
    )
    envelope = approved.listed(monkeypatch, outage)
    assert STREAM in approved.check(envelope, "release.r-down")["detail"]
    assert IDENTIFIER not in json.dumps(envelope)


def test_an_artists_unread_listing_is_recorded_without_it(monkeypatch):
    class Down(listed.UnlistableAct):
        get_albums = _raises

    monkeypatch.setattr(tidal_catalogue, "_pause", lambda _seconds: None)
    act = listed.ProviderArtist(
        "Act A", [listed.Release("a1", copyright=listed.HARBOUR)], artist_id="10"
    )
    client = listed.FakeClient(
        artists=[Down("Broken", "9"), act],
        albums=[listed.compilation_of(("Broken", "9"), ("Act A", "10"))],
    )
    (unread,) = listed.harbour_roster(client).unread
    assert STREAM in unread.reason and IDENTIFIER not in unread.reason


def _older_note(monkeypatch) -> None:
    """Three releases asked about, their notes in the words an older build kept."""
    fake = synced.three_new(monkeypatch)
    monkeypatch.setattr(fake, "release_tracks", _raises)
    with monkeypatch.context() as older:
        older.setattr(gate, "without_credentials", lambda text: text)
        drive(["label", "sync", "--next"])


def test_an_older_label_question_is_asked_again_and_answered_without_it(
    installed, monkeypatch, tmp_path
):
    _older_note(monkeypatch)
    older = _kept(tmp_path)
    assert older, "the older build's record holds no identifier, so nothing is tested"
    _code, envelope = drive(["label", "sync", "--next"])
    said = json.dumps(envelope)
    assert STREAM in said and IDENTIFIER not in said
    _code, envelope = drive(["label", "sync", "--label", synced.LABEL, "--answer", "all"])
    assert IDENTIFIER not in json.dumps(envelope)
    assert set(_kept(tmp_path)) <= set(older), "the answer copied it into another file"


def test_an_older_review_items_note_is_shown_and_exported_without_it(cfg, tmp_path):
    with review.open_store(cfg) as store:
        item = review.offer(
            store, queue=str(review.Queue.LABEL_RELEASE), kind="made-up",
            identity={"release": "r-1"}, payload={gate.GATE_NOTE_FIELD: f"unread ({SIGNED})"},
            handler_key="made-up",
        )
    code, envelope = drive(["review", "show", item.item_id])
    said = json.dumps(envelope)
    assert code == 0 and f"unread ({STREAM})" in said and IDENTIFIER not in said
    assert _kept(tmp_path), "the row itself was rewritten"
    out = tmp_path / "exported.json"
    drive(["review", "export", str(out)])
    text = out.read_text(encoding="utf-8")
    assert STREAM in text and IDENTIFIER not in text
