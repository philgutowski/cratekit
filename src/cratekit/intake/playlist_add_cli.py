"""``crate playlist add``: named tracks put on a playlist made by hand, or a new one beside it (U1142).

The engine is :mod:`cratekit.write.playlist_add`. The order is
:func:`cratekit.favorites.spine.run`'s: the backup acknowledgment before
anything is read (R-733), the plan on a handle opened to read and closed, the
explicit gate ``playlist.add.approve`` over the digested plan, then the write
on a handle opened to write, which takes the plan again and refuses a digest
that moved, and the read back of the exact order.

``--order FILE`` (U1152) places the rows in a playing order file's order
instead of appending, moving the tracks already there where the file says.

ON THE REHEARSAL RULE (U1092), WITH ITS ONE EXEMPTION (U1142). Every track
and the new playlist are adds; each held membership the order file moves, and
each the commit's closing up of a gap would move, is a change. A SMALL ADD IS NEVER REHEARSED, decided by
Phillip on 2026-12-17: an adds only plan at or under
``gates.rehearsal_threshold`` goes straight to its gate, read ``skipped``,
also when this verb has no recorded live apply and when its write code
changed since, by :attr:`rehearsal_verbs.Verb.small_adds_unrehearsed`, which
this verb alone sets. A plan over the threshold, or one that closes a gap,
still requires a rehearsal, as does one whose order file moves a track
already there, and ``--rehearse`` and ``--if-required`` work as
on ``favorites add``. The write handle is marked adds only whenever the plan
is, so a commit that would change what was there is refused and rolled back.

Layer: modules.
"""

from __future__ import annotations

from typing import Any

from cratekit.cli.output import Envelope, load_config
from cratekit.core import analysis_store, config, rb_writer, session
from cratekit.core.cause import Outcome
from cratekit.intake import land_native, rehearsal_rule, rehearsal_verbs
from cratekit.write import playlist_add

#: The gate, explicit: a write to the live library's playlists.
APPROVE_GATE = "playlist.add.approve"

#: The notes the verb carries on its warnings channel.
NOTHING = "playlist-add-nothing"
ADDED = "playlist-added"
ALREADY = "playlist-add-already"
IGNORED = "playlist-add-order-ignored"
PAIRED = "playlist-add-paired"
REHEARSED = "playlist-add-rehearsed"

#: The verb on the rehearsal rule, the one verb whose small add is never rehearsed (U1142).
VERB = rehearsal_verbs.Verb(
    name="playlist add",
    rehearse="crate playlist add, the same playlist, rows and order file, with --rehearse",
    small_adds_unrehearsed=True,
)

_ORIGIN = ("intake", "playlist_add_cli")


def _spine():
    """The favourites verbs' shared shape, read where it is called, since a toggle owns that package."""
    from cratekit.favorites import spine  # noqa: PLC0415 - read at call time, as the seams ask

    return spine


def build(parser, entry) -> None:
    """Declare the surface. ``entry`` is untyped so this layer does not name it."""
    del entry
    parser.add_argument(
        "playlist", nargs="?", default=None, metavar="PLAYLIST",
        help=(
            "the playlist to add to, by its row id or its path from the top of the tree, "
            "each folder's name joined by ' / '; with --new, the one row to put on the new "
            "playlist instead"
        ),
    )
    parser.add_argument("row", nargs="?", default=None, metavar="ROW", help="one content row id")
    parser.add_argument(
        "--rows", default=None, metavar="FILE",
        help="a file of content row ids, one per line, in playing order",
    )
    parser.add_argument(
        "--order", default=None, metavar="FILE",
        help=(
            "a playing order file, content row ids one per line: every track it names "
            "takes, in its order, the places those tracks hold, so a row added goes in "
            "where the set plays it and a track already there may move; every track it "
            "does not name keeps its place, and a row it names on neither the playlist "
            "nor the rows is ignored and named. Without it the rows go after the last track"
        ),
    )
    parser.add_argument(
        "--new", default=None, metavar="NAME",
        help=(
            "make a new playlist of this name holding exactly the rows given, in their "
            "order, in the folder of the playlist --beside names, which is left as it is"
        ),
    )
    parser.add_argument(
        "--beside", default=None, metavar="PLAYLIST",
        help="with --new, the playlist whose folder the new one is made in, by row id or path",
    )
    parser.add_argument(
        "--rehearse", action="store_true",
        help=(
            "rehearse the plan instead of asking to apply it: write it on a copy of the "
            "database in a scratch area of this run's own, check the copy, record the "
            "plan's digest and remove the area; nothing in the library is written"
        ),
    )
    parser.add_argument(
        "--if-required", action="store_true",
        help=(
            "rehearse only when the rehearsal rule requires it: the plan closes a gap, or "
            "its order file moves a track already there, or it holds more items than "
            "gates.rehearsal_threshold; otherwise nothing is copied and the answer says "
            "skipped, adds only, and why; implies --rehearse"
        ),
    )
    parser.set_defaults(_handler=playlist_add_verb)


def _order(args) -> tuple[str, ...] | None:
    """The playing order file's rows, or None when none was given (U1152)."""
    given = getattr(args, "order", None)
    if given is None:
        return None
    if getattr(args, "new", None) is not None:
        raise playlist_add.invalid(
            "--order is said only when adding to a playlist; a new playlist takes the rows "
            "in the order the rows give"
        )
    return playlist_add.order_ids(given)


def _asked(args) -> tuple[str, tuple[str, ...], str | None]:
    """The playlist named, the rows in order and the new name, as the command line gives them."""
    new = getattr(args, "new", None)
    beside = getattr(args, "beside", None)
    first, row = getattr(args, "playlist", None), getattr(args, "row", None)
    rows = getattr(args, "rows", None)
    if new is not None:
        if not beside or row is not None:
            raise playlist_add.invalid(
                "--new takes --beside PLAYLIST and the rows, one ROW or --rows FILE, and no "
                "playlist of its own"
            )
        return beside, playlist_add.row_ids(first, rows), new
    if beside:
        raise playlist_add.invalid("--beside is said only with --new NAME")
    if not first:
        raise playlist_add.invalid("name the playlist to add to, by its row id or its path")
    return first, playlist_add.row_ids(row, rows), None


def classify(planned: playlist_add.AddPlan) -> rehearsal_rule.Classified:
    """The plan split into adds and changes (U1142).

    Adds: each track put on the playlist and the new playlist made in its
    folder, renumbering no sibling. Changes: each membership already held that
    the order file moves to another place (U1152), and each the commit's
    closing up of the playlist's gaps would move, a membership counted once.
    """
    moving = {one.membership_id for one in planned.moves}
    changed = tuple(
        [
            f"the membership {one.membership_id} already held in the playlist "
            f"{planned.playlist_id} moves from place {one.before} to {one.after}, as the "
            f"order file places it"
            for one in planned.moves
        ]
        + land_native.gap_changes(one for one in planned.gaps if one[1] not in moving)
    )
    adds = len(planned.adds) + (1 if planned.new else 0)
    return rehearsal_rule.Classified(adds=adds, changes=len(changed), changed=changed)


def _paired(cfg: config.Config, planned: playlist_add.AddPlan) -> str | None:
    """The account playlist the written playlist is paired with, or None."""
    if planned.new:
        return None
    from cratekit.modules.outbound import pairs

    for account_id, pair in sorted(pairs.PairStore(cfg).all().items()):
        if str(pair.rekordbox_id) == planned.playlist_id:
            return str(account_id)
    return None


def _pairing(cfg: config.Config, planned: playlist_add.AddPlan) -> dict[str, str]:
    """The gate's line for a playlist paired with one on the account, or none."""
    paired = _paired(cfg, planned)
    if paired is None:
        return {}
    return {"paired": f"with the account playlist {paired}; the next crate sync pair pass "
                      f"carries the tracks to the account"}


def elsewhere(cfg: config.Config) -> playlist_add.Elsewhere:
    """What the verbs above the engine keep: the favourites, and the swipe app's two playlists.

    The favourites playlist by the favourites verbs' own chooser, so the guard
    and the writers name one playlist; Liked and Disliked by the ids the
    answers store records, since ``swipe apply`` takes off each track its
    answers do not hold. With no answers store nothing is recorded and none is
    made; a store that cannot be read refuses, as ``swipe apply`` would.
    """
    from cratekit.core import active_taxonomy  # noqa: PLC0415 - read with the plan
    from cratekit.favorites import placement  # noqa: PLC0415 - a toggle owns the package
    from cratekit.swipe import marks, store  # noqa: PLC0415 - a toggle owns the package

    kept: list[tuple[str, str]] = []
    if store.store_path(cfg).exists():
        with store.open_store(cfg) as held:
            recorded = store.read_context(held, cfg).playlists
        for role in marks.ROLES:
            kept.extend(
                (str(one), f"the swipe app's {marks.NAMES[role]} playlist, which swipe apply "
                           f"keeps to the standing answers")
                for one in recorded.get(role, ())
            )
    return playlist_add.Elsewhere(
        favourites=placement.source_name(active_taxonomy.load(cfg)), playlists=tuple(kept)
    )


def _rehearsed_write(planned: playlist_add.AddPlan, playlist: str, kept: playlist_add.Elsewhere):
    """The plan's write on a rehearsal's copy, on its one marked handle, read back."""

    def write(area_cfg: config.Config, db: Any) -> dict[str, Any]:
        done = playlist_add.apply(
            area_cfg, db, planned, analysis_roots=analysis_store.watch_roots(area_cfg),
            playlist=playlist, elsewhere=kept,
        )
        playlist_add.assert_read_back(done)
        return {"added": len(done.added), "made": planned.new, "moved": len(planned.moves)}

    return write


def _rehearse(
    ctx, cfg: config.Config, planned: playlist_add.AddPlan, playlist: str,
    kept: playlist_add.Elsewhere,
) -> Envelope:
    """``--rehearse``: the plan written on a copy and recorded, or skipped when not required."""
    data = playlist_add.payload(planned)
    if not planned.writes:
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=[_idle(planned)])
    needed = rehearsal_verbs.requirement(VERB, classify(planned), cfg)
    if getattr(ctx.args, "if_required", False) and not needed.required:
        said = rehearsal_verbs.skipped(planned.digest, needed)
        return ctx.envelope(data={**data, "totals": {**data["totals"], "rehearsal": said}})
    facts = rehearsal_verbs.rehearse(
        cfg, ctx.run.run_id, VERB, digest=planned.digest,
        plan=[str(item) for item in data["items"]], needed=needed,
        write=_rehearsed_write(planned, playlist, kept),
    )
    return ctx.envelope(
        data={**data, "totals": {**data["totals"], "rehearsal": facts}},
        warnings=[
            _spine().note(
                REHEARSED,
                f"the plan was rehearsed on a copy: {facts['added']} track(s) put on "
                f"{planned.written_path!r}"
                + (f" and {facts.get('moved', 0)} moved" if planned.order is not None else "")
                + ", read back in order and checked; nothing in the "
                "library was written, so run crate playlist add again, without --rehearse",
            )
        ],
    )


def _idle(planned: playlist_add.AddPlan) -> dict[str, str]:
    placed = "" if planned.order is None else ", each at the place the order file gives"
    ignored = (
        f"; the order file's row(s) {', '.join(planned.ignored)} are on neither the playlist "
        f"nor the rows, and were ignored"
        if planned.ignored else ""
    )
    return _spine().note(
        NOTHING,
        f"each of the {len(planned.asked)} row(s) asked for is on {planned.path!r} "
        f"already{placed}, so nothing was written{ignored}",
    )


def _told(cfg: config.Config, planned: playlist_add.AddPlan) -> list[dict[str, str]]:
    paired = _paired(cfg, planned)
    return _spine().notes(
        (
            planned.already,
            ALREADY,
            f"{len(planned.already)} row(s) are on {planned.path!r} already and are "
            f"skipped, "
            + ("neither moved nor doubled" if planned.order is None
               else "not doubled, and placed where the order file gives")
            + f": {', '.join(planned.already)}",
        ),
        (
            planned.ignored,
            IGNORED,
            f"{len(planned.ignored)} row(s) the order file names are on neither "
            f"{planned.path!r} nor the rows, and are ignored: {', '.join(planned.ignored)}",
        ),
        (
            paired,
            PAIRED,
            f"{planned.path!r} is paired with the account playlist {paired}; it is written "
            f"here, and the next crate sync pair pass carries the tracks to the account",
        ),
    )


def playlist_add_verb(ctx) -> Envelope:
    """Plan the named rows on the playlist, ask, then write them and read the order back."""
    cfg = load_config(_ORIGIN)
    named, ids, new = _asked(ctx.args)
    order = _order(ctx.args)
    kept = elsewhere(cfg)

    def planned_by() -> playlist_add.AddPlan:
        with _spine().handle(cfg) as db:
            return playlist_add.plan(
                cfg, db, playlist=named, ids=ids, new=new, elsewhere=kept, order=order
            )

    if getattr(ctx.args, "rehearse", False) or getattr(ctx.args, "if_required", False):
        # BEFORE THE PLAN IS BUILT (R-733), as the apply asks it.
        session.assert_backup_acknowledged(cfg)
        return _rehearse(ctx, cfg, planned_by(), named, kept)

    def judged(planned: playlist_add.AddPlan):
        needed = rehearsal_verbs.requirement(VERB, classify(planned), cfg)
        return needed, rehearsal_verbs.verdict(VERB, planned.digest, needed)

    def admit(planned: playlist_add.AddPlan, actor: str) -> None:
        needed, found = judged(planned)
        rehearsal_verbs.assert_may_apply(VERB, APPROVE_GATE, found, needed, actor=actor)

    def written(planned: playlist_add.AddPlan) -> playlist_add.Added:
        needed, found = judged(planned)
        with _spine().handle(cfg, write=True) as db, rb_writer.adds_only(
            db, needed.classified.adds_only
        ):
            done = playlist_add.apply(
                cfg, db, planned, analysis_roots=analysis_store.watch_roots(cfg), playlist=named,
                elsewhere=kept,
            )
        playlist_add.assert_read_back(done)
        rehearsal_verbs.prove(VERB, ctx.run.run_id, found, needed)
        return done

    def done(planned: playlist_add.AddPlan, result: playlist_add.Added):
        paired = _paired(cfg, planned)
        carried = (
            f"; it is paired with the account playlist {paired}, so the next crate sync "
            f"pair pass carries the tracks to the account"
            if paired else ""
        )
        made = f"made {planned.written_path!r} and put" if planned.new else "put"
        moved = (
            f" and moved {len(planned.moves)} track(s) already there" if planned.moves else ""
        )
        return {"added": len(result.added), "playlist": result.playlist_id}, _spine().note(
            ADDED,
            f"{made} {len(result.added)} track(s) on it{moved} in the order shown, read back "
            f"from the database: {planned.before} track(s) before, {planned.after} after"
            f"{carried}; undo with a restore of session {result.session_id}",
        )

    return _spine().run(
        ctx, cfg, APPROVE_GATE, playlist_add,
        planned=planned_by,
        written=written,
        idle=_idle,
        told=lambda planned: _told(cfg, planned),
        done=done,
        shown=lambda planned: {
            **playlist_add.facts(planned), **_pairing(cfg, planned),
            **rehearsal_verbs.facts(*judged(planned)),
        },
        admit=admit,
    )


__all__ = [
    "ADDED", "ALREADY", "APPROVE_GATE", "IGNORED", "NOTHING", "PAIRED", "REHEARSED", "VERB", "build",
    "classify", "elsewhere", "playlist_add_verb",
]
