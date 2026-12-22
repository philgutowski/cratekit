"""U1193: ``crate favorites backfill``, ``split`` and ``order`` on the rehearsal rule.

``split`` and ``order`` change what exists in every item, so each apply needs
its rehearsal. ``backfill`` is read as the landing reads its owned hearts: a
membership is an add, a colour, a month made among months and a gap closed are
changes. Once planned, no write asks the account anything."""

from __future__ import annotations

import pytest

from cratekit.core.exit_codes import ExitCode
from cratekit.favorites import backfill, backfill_cli, order, order_cli, rehearsed, split_cli
from tests import _rehearsed_acts as acts
from tests.cli_drive import drive
from tests.test_favorites_backfill import (
    NOV,
    SEP,
    _deep_row,
    _paint,
    _put,
    _rows,
    _sql,
)
from tests.test_favorites_backfill import VERB as BACKFILL
from tests.test_favorites_backfill import _silent as _silent  # noqa: PLC0414
from tests.test_favorites_backfill import given as given  # noqa: PLC0414
from tests.test_favorites_backfill import home as home  # noqa: PLC0414
from tests.test_favorites_backfill import silence as silence  # noqa: PLC0414
from tests.test_favorites_order import VERB as ORDER
from tests.test_favorites_order import _make, _order, _playlist_rows, _seq, _set
from tests.test_favorites_split import NOV as NOV_ISO
from tests.test_favorites_split import OCT, _removed
from tests.test_favorites_split import VERB as SPLIT
from tests.test_favorites_split import staged as staged  # noqa: PLC0414
from tests.test_intake_land_hearts_native import PINK_ID, SOURCE, _colour_of, _favorites
from tests.test_intake_land_hearts_native import pinned_day as pinned_day  # noqa: PLC0414
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414
from tests.test_label_workers import one_parser as one_parser  # noqa: PLC0414 - fixture


def _gap(cfg, playlist_id: str, row: str, place: int) -> None:
    _sql(
        cfg, "UPDATE djmdSongPlaylist SET TrackNo = ? WHERE PlaylistID = ? AND ContentID = ?",
        (place, playlist_id, row),
    )


def _read(cfg, cli) -> tuple[object, rehearsed.Reading]:
    """The verb's live plan and what it reads beside it, on one handle."""
    found: list = []
    plan = cli.planned(
        cfg, source=SOURCE, seen=lambda db, plan: found.append(cli.beside(db, plan))
    )
    return plan, found[0]


def _rehearsed_with_no_account(monkeypatch, verb: list[str], fake) -> None:
    """The verb rehearsed, its plan free to ask the account and its write failing on any ask."""
    from cratekit.label import catalogue

    real = rehearsed.rehearsal_verbs.rehearse

    def cut_off(*args, **kwargs):
        with monkeypatch.context() as patched:
            patched.setattr(catalogue, "resolve", lambda *_a, **_k: pytest.fail("the account was asked"))
            return real(*args, **kwargs)

    monkeypatch.setattr(rehearsed.rehearsal_verbs, "rehearse", cut_off)
    before = fake.heart_listings
    acts.rehearsed(verb)
    assert fake.heart_listings == before + 1, "the plan alone asked"


# favorites order


@pytest.mark.rehearsal_unproven
def test_an_order_is_refused_unrehearsed_then_rehearsed_then_lands_and_proves(home, monkeypatch):
    cfg, folder_id, _source_id = home
    _make(cfg, folder_id, "2026-08", "2026-10")
    refused = acts.refused_unrehearsed(cfg, ORDER)
    assert acts.shown(refused)["plan writes"] == {"adds": 0, "changes": 2}
    said = acts.rehearsed_untouched(cfg, ORDER)
    assert said["moved"] == 2
    assert said["changed"] == [
        "the playlist '2026-10' moves from position 3 to 2",
        "the playlist '2026-08' moves from position 2 to 3",
    ]
    assert _order(cfg, folder_id) == [SOURCE, "2026-08", "2026-10"]
    acts.refused_for_other_code(cfg, ORDER, monkeypatch)
    acts.lands_and_proves(ORDER)
    assert _order(cfg, folder_id) == [SOURCE, "2026-10", "2026-08"]


def test_a_playlist_moved_by_hand_after_the_rehearsal_is_refused_until_rehearsed_again(home):
    """The order it will read is the same, so the gate's digest is too; what is written is not."""
    cfg, folder_id, _source_id = home
    made = _make(cfg, folder_id, "2026-08", "2026-09", "2026-10")
    first = acts.rehearsed(ORDER)
    eight, nine = made["2026-08"], made["2026-09"]
    _set(cfg, "Seq", **{eight: _seq(cfg, nine), nine: _seq(cfg, eight)})
    before = _playlist_rows(cfg)
    refused = acts.asked(ORDER)
    assert acts.shown(refused)["digest"] == first["data"]["digest"]
    assert acts.verdict(refused) == "none"
    code, failed = acts.answered(refused, ORDER)
    assert code != acts.OK and failed["cause"]["reason"] == "rehearsal-required", failed
    assert _playlist_rows(cfg) == before
    acts.rehearsed(ORDER)
    code, acted = acts.answered(acts.asked(ORDER), ORDER)
    assert code == acts.OK, acted
    assert _order(cfg, folder_id) == [SOURCE, "2026-10", "2026-09", "2026-08"]


def test_a_proven_verb_that_only_changes_is_still_always_rehearsed(home):
    cfg, folder_id, _source_id = home
    _make(cfg, folder_id, "2026-08", "2026-10")
    acts.refused_unrehearsed(cfg, ORDER, "session")
    for verb in (ORDER, SPLIT):
        # Neither verb offers it: its rule always asks a rehearsal.
        assert drive([*verb, "--if-required"])[0] == int(ExitCode.USAGE)


def test_a_folder_in_order_rehearses_nothing(home):
    cfg, folder_id, _source_id = home
    _make(cfg, folder_id, "2026-10", "2026-08")
    before = acts.everything(cfg)
    code, said = drive([*ORDER, "--rehearse"])
    assert code == acts.OK and said["outcome"] == "no_op", said
    assert [w["code"] for w in said["warnings"]] == [order_cli.IN_ORDER]
    assert acts.everything(cfg) == before


def test_an_order_moved_after_its_gate_is_refused_on_the_handle_that_writes(home, monkeypatch):
    cfg, folder_id, _source_id = home
    made = _make(cfg, folder_id, "2026-08", "2026-09", "2026-10")
    acts.rehearsed(ORDER)
    eight, nine = made["2026-08"], made["2026-09"]
    acts.moved_after_the_gate(
        ORDER, monkeypatch,
        lambda: _set(cfg, "Seq", **{eight: _seq(cfg, nine), nine: _seq(cfg, eight)}),
    )
    assert _order(cfg, folder_id) == [SOURCE, "2026-09", "2026-08", "2026-10"]


def test_a_copy_that_does_not_read_back_is_no_rehearsal(home, monkeypatch):
    cfg, folder_id, _source_id = home
    _make(cfg, folder_id, "2026-08", "2026-10")
    with monkeypatch.context() as patched:
        patched.setattr(order, "_read_back", lambda _db, _planned: ("the folder reads otherwise",))
        code, failed = drive([*ORDER, "--rehearse"])
    assert code != acts.OK and "the folder reads otherwise" in failed["cause"]["message"], failed
    assert acts.verdict(acts.asked(ORDER)) == "none"


def test_a_rehearsal_that_wrote_live_library_state_is_refused_as_a_defect(home, monkeypatch):
    from cratekit.core import config

    cfg, folder_id, _source_id = home
    _make(cfg, folder_id, "2026-08", "2026-10")
    stray, real = config.library_state_dir(cfg) / "stray.json", order.apply

    def straying(*args, **kwargs):
        stray.write_text("{}")
        return real(*args, **kwargs)

    with monkeypatch.context() as patched:
        patched.setattr(order, "apply", straying)
        code, failed = drive([*ORDER, "--rehearse"])
    assert code != acts.OK and "live library state" in failed["cause"]["message"], failed
    assert acts.verdict(acts.asked(ORDER)) == "none"


# favorites split


@pytest.mark.rehearsal_unproven
def test_a_split_is_refused_unrehearsed_and_its_rehearsal_retires_on_the_copy_alone(
        staged, monkeypatch):
    hearts = {"One": OCT.format(day=1), "Two": NOV_ISO}
    cfg, folder_id, (q4,), fake = staged(hearts, ("2026-Q4", "One", "Two"))
    refused = acts.refused_unrehearsed(cfg, SPLIT)
    # Two months filled and one quarter retired, each a change.
    assert acts.shown(refused)["plan writes"] == {"adds": 0, "changes": 3}
    said = acts.rehearsed_untouched(cfg, SPLIT)
    assert (said["added"], said["created"], said["retired"]) == (2, 2, 1)
    assert "the quarter playlist '2026-Q4' is retired" in said["changed"]
    assert not _removed(cfg, q4)
    assert set(_favorites(cfg, folder_id)) == {SOURCE, "2026-Q4"}
    acts.refused_for_other_code(cfg, SPLIT, monkeypatch)
    acts.lands_and_proves(SPLIT)
    assert _removed(cfg, q4)
    assert set(_favorites(cfg, folder_id)) == {SOURCE, "2026-10", "2026-11"}


def test_what_a_month_holds_moved_after_the_rehearsal_makes_it_no_rehearsal(staged):
    """The digest never covers what the months hold, so a run stopped between commits finishes."""
    hearts = {"One": OCT.format(day=1), "Two": OCT.format(day=2)}
    cfg, folder_id, _quarters, _fake = staged(hearts, ("2026-Q4", "One", "Two"))
    october = _make(cfg, folder_id, "2026-10")["2026-10"]
    first = acts.rehearsed(SPLIT)
    _put(cfg, october, _rows(cfg)["One"])
    refused = acts.asked(SPLIT)
    assert acts.shown(refused)["digest"] == first["data"]["digest"]
    assert acts.verdict(refused) == "none"
    plan, read = _read(cfg, split_cli)
    assert read.adds == (["2026-10", october, [_rows(cfg)["Two"]]],)


def _split_rehearsed(staged) -> tuple:
    """October holding a row of its own, One and Two to join it from the quarter, rehearsed."""
    hearts = {"One": OCT.format(day=1), "Two": OCT.format(day=2)}
    cfg, folder_id, (q4,), _fake = staged(hearts, ("2026-Q4", "One", "Two"))
    october = _make(cfg, folder_id, "2026-10")["2026-10"]
    _put(cfg, october, _rows(cfg)["One"])
    acts.rehearsed(SPLIT)
    assert acts.verdict(acts.asked(SPLIT)) == "equal"
    return cfg, folder_id, q4, october


@pytest.mark.parametrize("moved", ["a row twice in the quarter", "a place in the month", "a seat"])
def test_whatever_the_split_would_write_moved_after_the_rehearsal_makes_it_none(staged, moved):
    """The quarter is retired with every membership it holds, so what it holds is in the key too."""
    cfg, _folder_id, q4, october = _split_rehearsed(staged)
    if moved == "a row twice in the quarter":
        _put(cfg, q4, _rows(cfg)["One"])
    elif moved == "a place in the month":
        _gap(cfg, october, _rows(cfg)["One"], 4)
    else:
        _set(cfg, "Seq", **{q4: 9})
    assert acts.verdict(acts.asked(SPLIT)) == "none"


def test_a_split_moved_after_its_gate_is_refused_on_the_handle_that_writes(staged, monkeypatch):
    cfg, _folder_id, q4, october = _split_rehearsed(staged)
    acts.moved_after_the_gate(
        SPLIT, monkeypatch, lambda: _gap(cfg, october, _rows(cfg)["One"], 4)
    )
    assert not _removed(cfg, q4)


def test_a_library_with_no_quarter_rehearses_nothing(home):
    cfg, _folder_id, _source_id = home
    code, said = drive([*SPLIT, "--rehearse"])
    assert code == acts.OK and said["outcome"] == "no_op", said
    assert [w["code"] for w in said["warnings"]] == [split_cli.NOTHING_TO_SPLIT]


def test_a_split_s_write_asks_the_account_nothing(staged, monkeypatch):
    """One member no job dates, so the plan lists the account; the copy's write does not."""
    cfg, _folder_id, (q3,), fake = staged(
        {"Summer": None}, ("2026-Q3", "Summer"), dates={"Summer": SEP}
    )
    _rehearsed_with_no_account(monkeypatch, SPLIT, fake)
    assert not _removed(cfg, q3)


# favorites backfill


def _ready(given, *titles: str) -> tuple:
    """Owned hearts already Pink whose month is made and holds one row: placing them only adds."""
    cfg, folder_id, source_id, fake = given(dict.fromkeys(titles))
    for title in titles:
        _paint(cfg, title, PINK_ID)
    _make(cfg, folder_id, "2026-09")
    return cfg, folder_id, source_id, fake


@pytest.mark.rehearsal_unproven
def test_a_backfill_that_colours_is_refused_unrehearsed_then_lands_and_proves(given, monkeypatch):
    cfg, folder_id, _source_id, _fake = given({"Same Girl": None})
    _make(cfg, folder_id, "2026-09")
    refused = acts.refused_unrehearsed(cfg, BACKFILL)
    assert acts.shown(refused)["plan writes"] == {"adds": 2, "changes": 1}
    said = acts.rehearsed_untouched(cfg, BACKFILL)
    assert (said["added"], said["created"], said["coloured"]) == (2, 0, 1)
    assert _colour_of(cfg, "Same Girl") in ("", "0") and _favorites(cfg, folder_id)[SOURCE] == []
    acts.refused_for_other_code(cfg, BACKFILL, monkeypatch)
    acts.lands_and_proves(BACKFILL)
    assert _colour_of(cfg, "Same Girl") == PINK_ID
    assert _favorites(cfg, folder_id) == {SOURCE: ["Same Girl"], "2026-09": ["Same Girl"]}


def test_a_backfill_of_memberships_alone_is_skipped_and_applied(given):
    cfg, folder_id, _source_id, _fake = _ready(given, "Same Girl", "Fractals")
    code, alone = drive([*BACKFILL, "--rehearse", "--if-required"])
    assert code == acts.OK and alone["data"]["totals"]["rehearsal"]["verdict"] == "skipped", alone
    refused = acts.asked(BACKFILL)
    assert acts.verdict(refused) == "skipped"
    assert acts.shown(refused)["plan writes"] == {"adds": 4, "changes": 0}
    code, acted = acts.answered(refused, BACKFILL)
    assert code == acts.OK, acted
    assert sorted(_favorites(cfg, folder_id)["2026-09"]) == ["Fractals", "Same Girl"]


def test_a_colour_a_month_made_and_a_gap_closed_are_each_a_change(given, silence):
    cfg, folder_id, source_id, _fake = _ready(given, "Same Girl")
    plan, read = _read(cfg, backfill_cli)
    assert backfill_cli.classify(plan, read.gaps).adds_only
    # A gap: the row held already sits at place 3 of one.
    held = _deep_row(cfg, silence, "Held")
    _paint(cfg, "Held", PINK_ID)
    _put(cfg, source_id, held)
    _gap(cfg, source_id, held, 3)
    plan, read = _read(cfg, backfill_cli)
    (gap,) = backfill_cli.classify(plan, read.gaps).changed
    assert "moves from place 3 to 1" in gap
    _gap(cfg, source_id, held, 1)
    # A colour.
    _paint(cfg, "Same Girl", "0")
    plan, read = _read(cfg, backfill_cli)
    (colour,) = backfill_cli.classify(plan, read.gaps).changed
    assert colour.endswith("takes the Pink colour")
    _paint(cfg, "Same Girl", PINK_ID)
    # A month made among a month already there.
    _sql(cfg, "UPDATE djmdPlaylist SET Name = '2026-08' WHERE Name = ?", ("2026-09",))
    plan, read = _read(cfg, backfill_cli)
    (made,) = backfill_cli.classify(plan, read.gaps).changed
    assert "'2026-09' is made among the months" in made


def test_an_adds_only_backfill_whose_commit_rewrites_a_row_is_refused_and_rolled_back(
        given, silence, monkeypatch):
    cfg, folder_id, _source_id, _fake = _ready(given, "Same Girl")
    held = _deep_row(cfg, silence, "Held")
    real = backfill.apply

    def rewriting(cfg, db, approved, **kwargs):
        db.get_content(ID=held).ColorID = "4"
        return real(cfg, db, approved, **kwargs)

    monkeypatch.setattr(backfill, "apply", rewriting)
    code, failed = acts.answered(acts.asked(BACKFILL), BACKFILL)
    assert code != acts.OK and failed["cause"]["reason"] == "adds-only-violated", failed
    assert _favorites(cfg, folder_id)[SOURCE] == []
    assert _colour_of(cfg, "Held") != "4"


def test_a_place_moved_after_the_rehearsal_makes_it_no_rehearsal_of_the_backfill(given, silence):
    cfg, _folder_id, source_id, _fake = given({"Same Girl": None})
    held = _deep_row(cfg, silence, "Held")
    _put(cfg, source_id, held)
    first = acts.rehearsed(BACKFILL)
    _gap(cfg, source_id, held, 5)
    refused = acts.asked(BACKFILL)
    assert acts.shown(refused)["digest"] == first["data"]["digest"]
    assert acts.verdict(refused) == "none"


@pytest.mark.parametrize("moved", ["a place in the month", "a seat"])
def test_a_month_or_a_seat_moved_after_the_rehearsal_makes_it_none_of_the_backfill(
        given, silence, moved):
    cfg, folder_id, _source_id, _fake = given({"Same Girl": None})
    held = _deep_row(cfg, silence, "Held")
    month = _make(cfg, folder_id, "2026-09")["2026-09"]
    _put(cfg, month, held)
    acts.rehearsed(BACKFILL)
    assert acts.verdict(acts.asked(BACKFILL)) == "equal"
    if moved == "a seat":
        _set(cfg, "Seq", **{month: 9})
    else:
        _gap(cfg, month, held, 5)
    assert acts.verdict(acts.asked(BACKFILL)) == "none"


def test_a_backfill_moved_after_its_gate_is_refused_on_the_handle_that_writes(
        given, silence, monkeypatch):
    cfg, folder_id, source_id, _fake = given({"Same Girl": None})
    held = _deep_row(cfg, silence, "Held")
    _put(cfg, source_id, held)
    acts.rehearsed(BACKFILL)
    acts.moved_after_the_gate(BACKFILL, monkeypatch, lambda: _gap(cfg, source_id, held, 5))
    assert _colour_of(cfg, "Same Girl") in ("", "0")
    assert _favorites(cfg, folder_id)[SOURCE] == ["Held"]


def test_a_backfill_s_write_asks_the_account_nothing(given, monkeypatch):
    _cfg, _folder_id, _source_id, fake = given({"Same Girl": None}, {"Same Girl": NOV})
    _rehearsed_with_no_account(monkeypatch, BACKFILL, fake)


def test_a_backfill_with_nothing_to_place_rehearses_nothing_and_shows_no_requirement(home, given):
    cfg = home[0]
    given.account({})
    before = acts.everything(cfg)
    code, said = drive([*BACKFILL, "--rehearse"])
    assert code == acts.OK and said["outcome"] == "no_op", said
    assert [w["code"] for w in said["warnings"]] == [backfill_cli.NOTHING_TO_PLACE]
    assert acts.everything(cfg) == before
    refused = acts.asked(BACKFILL)
    assert not {"plan writes", "rehearsal requirement", "rehearsal_verdict"} & set(acts.shown(refused))


def test_a_rehearsal_with_no_acknowledgment_refuses_before_anything_is_planned(given):
    from cratekit.core import session

    cfg, _folder_id, _source_id, fake = given({"Same Girl": None})
    session.ack_path(cfg).unlink()
    before = fake.heart_listings
    code, refused = drive([*BACKFILL, "--rehearse"])
    assert code == int(ExitCode.ACK_REQUIRED), refused
    assert fake.heart_listings == before


def test_a_copy_that_is_not_what_the_plan_read_is_no_rehearsal(home, monkeypatch):
    """The copy is taken after the plan, so a playlist moved in between is refused, not recorded."""
    cfg, folder_id, _source_id = home
    made = _make(cfg, folder_id, "2026-08", "2026-09", "2026-10")
    real = order_cli.rehearsed.rehearsal_verbs.rehearse

    def moved_first(*args, **kwargs):
        eight, nine = made["2026-08"], made["2026-09"]
        _set(cfg, "Seq", **{eight: _seq(cfg, nine), nine: _seq(cfg, eight)})
        return real(*args, **kwargs)

    monkeypatch.setattr(order_cli.rehearsed.rehearsal_verbs, "rehearse", moved_first)
    code, failed = drive([*ORDER, "--rehearse"])
    assert code != acts.OK and failed["cause"]["reason"] == "decision-stale", failed
    assert acts.verdict(acts.asked(ORDER)) == "none"


def test_the_four_verbs_name_the_command_that_rehearses_them_and_the_landing_s_write_code():
    from cratekit.favorites import refresh_cli
    from cratekit.intake import land_cli

    for cli in (refresh_cli, backfill_cli, split_cli, order_cli):
        assert cli.VERB.rehearse == f"crate {cli.VERB.name} --rehearse"
        assert cli.VERB.sources == land_cli.WRITE_SOURCES
        assert not cli.VERB.small_adds_unrehearsed
