"""R-3149: a label verb keeps and prints no account identifier from a provider's error.

One test per place a label verb takes an error's words outside a cause. Every
address and identifier is made up, and nothing reaches a provider.
"""

from __future__ import annotations

import json
from pathlib import Path

from cratekit.label import tidal_catalogue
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
