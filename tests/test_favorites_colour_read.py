"""The favourites colour read against a real open, and a library that is not there."""

from __future__ import annotations

import pytest

from cratekit.core import rb_writer
from cratekit.core.exit_codes import ExitCode
from cratekit.favorites import cli as favorites_cli
from tests.cli_drive import drive
from tests.test_outbound_workers import favorites_verb
from tests.test_rb_writer_db import _build_disposable_database, _row
from tests.test_sync_all import _confirmed, exported, installed  # noqa: F401

pytestmark = pytest.mark.real_pink_read


@pytest.fixture
def closed(monkeypatch):
    """Rekordbox and its agent read as closed, which a temporary library cannot say."""
    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: False)
    monkeypatch.setattr(rb_writer, "rekordbox_agent_running", lambda: False)


@pytest.mark.parametrize("gone", ["file", "directory"])
def test_a_missing_database_is_the_opens_own_cause_under_sync_favorites(
    installed, exported, closed, monkeypatch, gone  # noqa: F811
):
    target = installed.library.root / "absent" / "master.db"
    if gone == "file":
        target.parent.mkdir(parents=True)
    monkeypatch.setattr(rb_writer, "live_db_path", lambda cfg=None: target)
    code, refused = drive(favorites_verb(exported))
    assert code != int(ExitCode.OK), refused
    expected = "library-database-missing" if gone == "file" else "library-directory-missing"
    assert refused["cause"]["reason"] == expected, refused


def test_a_missing_database_is_the_favourites_refusal_under_sync_all(
    installed, exported, closed, monkeypatch  # noqa: F811
):
    target = installed.library.root / "absent" / "master.db"
    target.parent.mkdir(parents=True)
    monkeypatch.setattr(rb_writer, "live_db_path", lambda cfg=None: target)
    code, envelope = drive(["sync", "all", "--export", str(exported)])
    # Every source refuses on its own here, the favourites one with the open's own cause.
    assert code != int(ExitCode.OK), envelope
    assert envelope["cause"]["reason"] != "internal-error", envelope
    sources = envelope["cause"]["detail"]["sources"]
    assert sources["summary"]["not_queued"]["favorites"] == "library-database-missing"
    checks = {check["key"]: check for check in sources["checks"]}
    assert checks["sync.favorites"]["remedy"] == "mount-library-volume"
    assert "sync.favorites.inbound" in checks


def test_the_real_read_finds_the_pink_row_in_a_disposable_library(installed, closed, monkeypatch):  # noqa: F811
    from pyrekordbox.db6 import tables
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    target = installed.library.root / "disposable" / "master.db"
    _build_disposable_database(target)
    engine = create_engine(f"sqlite:///{target}")
    with Session(engine) as session:
        session.add(_row(tables.DjmdColor, ID="1", ColorCode=1, SortKey=1, Commnt="Pink"))
        session.add(_row(tables.DjmdColor, ID="2", ColorCode=2, SortKey=2, Commnt="Red"))
        session.query(tables.DjmdContent).filter_by(ID="1").update({"ColorID": "1"})
        session.query(tables.DjmdContent).filter_by(ID="2").update({"ColorID": "2"})
        session.commit()
    engine.dispose()
    monkeypatch.setattr(rb_writer, "live_db_path", lambda cfg=None: target)
    assert favorites_cli.read_pink_track_ids(installed) == ("1",)


def test_the_real_read_takes_blue_and_purple_as_favourites_too(installed, closed, monkeypatch):  # noqa: F811
    """U1066. Phil's Blue and Lisa's Purple are favourites to the sweep; Red is not."""
    from pyrekordbox.db6 import tables
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    target = installed.library.root / "disposable" / "master.db"
    _build_disposable_database(target)
    engine = create_engine(f"sqlite:///{target}")
    with Session(engine) as session:
        for code, name in enumerate(("Pink", "Red", "Blue", "Purple"), start=1):
            session.add(_row(tables.DjmdColor, ID=str(code), ColorCode=code, SortKey=code, Commnt=name))
        session.query(tables.DjmdContent).filter_by(ID="1").update({"ColorID": "3"})
        session.query(tables.DjmdContent).filter_by(ID="2").update({"ColorID": "4"})
        session.commit()
    engine.dispose()
    monkeypatch.setattr(rb_writer, "live_db_path", lambda cfg=None: target)
    assert set(favorites_cli.read_pink_track_ids(installed)) == {"1", "2"}
    with Session(create_engine(f"sqlite:///{target}")) as session:
        session.query(tables.DjmdContent).filter_by(ID="2").update({"ColorID": "2"})
        session.commit()
    assert favorites_cli.read_pink_track_ids(installed) == ("1",), "Red is no favourite"
