"""``crate tag suggest``: offer a genre for a row with none, behind one gate (U114).

THE ORDER IS ``tag rows``'S, so a running rekordbox refuses BEFORE ANY FILE IS
WRITTEN. THE FILE IS WRITTEN FIRST AND THE ROW SECOND, the rows whose file read
back going through :func:`cratekit.tagging.rows.apply_rows`; a row write that
fails after its file leaves what ``tag rows`` repairs. ``--band``, ``--leave``
and ``--set`` choose what is written and are covered by the digest, so the
applying run takes the same flags. ``--catalogue`` asks the catalogues, paced,
and keeps their answers a week so the applying run reads the same ones.
``--playlist`` (U1153) limits the plan to the rows the named playlists hold,
resolved as ``playlist add`` resolves its playlist, before any lookup; the
scope is digested and kept on the run, so a continue plans the same scope.

ON THE REHEARSAL RULE, EVERY WRITE (U1179, :mod:`cratekit.tagging.rehearsed`):
``crate --run RUN tag suggest --rehearse``, with the run's own flags, writes the
rows of the plan its gate showed on a copy, no file touched and NO CATALOGUE
ASKED, the kept answers read; an apply no equal rehearsal covers is refused for
every actor. The refusal is :func:`tag_suggest`'s, not :func:`apply_plan`'s,
which ``tag campaign`` calls.

Layer: modules. It names :mod:`cratekit.cli.output` and nothing else from the
command-line layer, for the reason ``adopt.apply_cli`` gives.
"""

from __future__ import annotations

from typing import Any

from cratekit.adopt import placements
from cratekit.cli.output import Envelope, confirm_gate, load_config
from cratekit.core import active_taxonomy, analysis_store, config, rb_writer, session, taxonomy
from cratekit.core.cause import CratekitError, Outcome, refuse
from cratekit.intake import file_steps, rehearsal_verbs
from cratekit.tagging import not_a_genre, plan_verbs, rehearsed, rows, searchers, suggest
from cratekit.tagging.plan_verbs import counted, named, warning
from cratekit.write import playlist_add

#: The explicit gate a write is asked behind.
CONFIRM_GATE = "tag.suggest.confirm"

#: The warnings: nothing to write, what was written and read back, candidates
#: left, rows whose file has a genre ``tag rows`` writes, files not read,
#: candidates the catalogue could not be read for, an identifier given to
#: ``--leave`` or ``--set`` naming no candidate, and a plan rehearsed.
NOTHING_TO_WRITE = "suggest-nothing-to-write"
GENRES_WRITTEN = "suggest-genre-written"
ROWS_LEFT = "suggest-left"
FILE_AHEAD = "suggest-file-has-genre"
FILES_NOT_READ = "suggest-file-not-read"
CATALOGUE_UNREAD = "suggest-catalogue-unread"
UNMATCHED = "suggest-unmatched"
REHEARSED = "suggest-rehearsed"

#: The verb as the rehearsal rule records it (U1179).
VERB = rehearsal_verbs.Verb(
    name="tag suggest", rehearse="crate --run RUN tag suggest, the run's flags, with --rehearse",
    sources=rehearsed.SOURCES,
)

#: What the majority refusal says cannot be done until a prefix rule exists.
_BLOCKED = "no row's genre can be suggested"

_ORIGIN = ("tagging", "suggest_cli")


def build(parser, entry) -> None:
    """Declare the verb. It reads the whole collection."""
    del entry
    parser.add_argument(
        "--band",
        choices=suggest.BANDS,
        default=suggest.HIGH,
        help="the weakest band of suggestion to write; high unless you say otherwise",
    )
    parser.add_argument(
        "--leave",
        action="append",
        default=[],
        metavar="CONTENT_ID",
        help="leave this row without a genre; repeat it for each row, and give "
        "the same rows again on the run that applies",
    )
    parser.add_argument(
        "--set",
        action="append",
        default=[],
        dest="pick",
        metavar="CONTENT_ID=GENRE",
        help="write this genre on this row whatever was suggested, which is how "
        "a split is written; the genre must be one the taxonomy declares",
    )
    parser.add_argument(
        "--catalogue",
        action="store_true",
        help="also ask the catalogues tag folder asks, paced, once per row, and "
        "Deezer past a refusing Beatport once Discogs answered; the answers are "
        "kept a week so the run that applies reads the same ones",
    )
    parser.add_argument(
        "--playlist",
        action="append",
        default=[],
        metavar="PATH",
        help="offer only the rows this playlist holds, by its row id or its path "
        "from the top of the tree; a folder takes every playlist under it; repeat "
        "it for more, and the run continues on the same scope without it",
    )
    rehearsed.add_flag(
        parser, more="; the catalogues are not asked, their kept answers are read"
    )
    parser.set_defaults(_handler=tag_suggest)


def _invalid(message: str, detail: dict[str, Any]) -> CratekitError:
    return refuse("review-selection-invalid", message, origin=_ORIGIN, detail=detail)


def _members(db, playlists: list[str]) -> frozenset[str]:
    """The content rows the playlists hold, removed memberships left out, and a
    marker that cannot say is not live (R-758)."""
    from sqlalchemy import text  # noqa: PLC0415 - the read handle brings it

    found: set[str] = set()
    for start in range(0, len(playlists), 400):
        chunk = playlists[start : start + 400]
        marks = ", ".join(f":p{n}" for n in range(len(chunk)))
        found.update(
            str(row[0])
            for row in db.session.execute(
                text(
                    f"SELECT ContentID FROM {rb_writer.MEMBERSHIP_TABLE} "
                    f"WHERE CAST(PlaylistID AS TEXT) IN ({marks}) "
                    f"AND {rb_writer.SOFT_DELETE_COLUMN} = 0"
                ),
                {f"p{n}": value for n, value in enumerate(chunk)},
            ).fetchall()
        )
    return frozenset(found)


def scope_of(db, named: list[str]) -> suggest.Scope:
    """The rows ``--playlist`` names, through ``playlist add``'s own chooser, or
    the refusal: an unknown or ambiguous path, a removed or smart playlist named,
    or a scope reaching no playlist. A smart or unrecorded node under a named
    folder is passed and listed, since the tree stores no rows for it."""
    nodes = playlist_add.read_nodes(db)
    taken: dict[str, str] = {}
    passed: list[str] = []
    for one in named:
        node = playlist_add.find(nodes, one)
        path = nodes.path(node)
        if not all(link.live for link in nodes.chain(node)):
            raise _invalid(
                f"--playlist {one!r} reaches {path!r}, which is removed or under a "
                f"removed folder, so it holds no rows to offer",
                {"playlist": one},
            )
        if node.kind == 0:
            taken[node.playlist_id] = path
            continue
        if node.kind != 1:
            raise _invalid(
                f"--playlist {one!r} reaches {path!r}, which is not a playlist the "
                f"tree stores rows for (a smart one, or of no recorded kind); name a "
                f"playlist or a folder",
                {"playlist": one, "kind": node.kind},
            )
        for under in nodes.by_id.values():
            chain = nodes.chain(under)
            if under is node or node not in chain or not all(n.live for n in chain):
                continue
            if under.kind == 0:
                taken[under.playlist_id] = nodes.path(under)
            elif under.kind != 1:
                passed.append(nodes.path(under))
    if not taken:
        raise _invalid(
            f"--playlist {', '.join(repr(one) for one in named)} reaches no playlist, "
            f"so there are no rows to offer",
            {"playlists": list(named)},
        )
    ordered = sorted(taken)
    return suggest.Scope(
        named=tuple(named),
        playlists=tuple(ordered),
        content_ids=_members(db, ordered),
        passed=tuple(sorted(set(passed))),
    )


def _scoped(ctx, given: list[str]) -> list[str]:
    """The scope this run plans on: the one it was first planned on, kept on the
    run, when a continue names none; a continue naming another is refused, since
    an approval is bound to one scope and a continue never widens it."""
    kept = ctx.run.frozen.get(CONFIRM_GATE)
    recorded = kept.get("playlists") if isinstance(kept, dict) else None
    if recorded is None:
        return given
    recorded = [str(one) for one in recorded]
    if given and given != recorded:
        raise _invalid(
            f"this run was planned on --playlist {', '.join(map(repr, recorded))}, and "
            f"a continue may not name another scope; continue it with no --playlist, "
            f"or start a new run for the other one",
            {"recorded": recorded, "given": given},
        )
    return recorded


def picks(values: list[str], declared: taxonomy.Taxonomy) -> dict[str, str]:
    """Each ``--set`` as a content identifier and a genre, refused before any row is
    read when malformed, not suggestable, or naming one row twice."""
    found: dict[str, str] = {}
    for value in values:
        content_id, sep, genre = value.partition("=")
        content_id, genre = content_id.strip(), genre.strip()
        if not sep or not content_id or not genre:
            raise refuse(
                "review-selection-invalid",
                f"--set {value!r} is not CONTENT_ID=GENRE",
                origin=_ORIGIN,
                detail={"set": value},
            )
        if not suggest.suggestable(declared, genre):
            refused = not_a_genre.why_not(declared, genre)
            raise refuse(
                "review-selection-invalid",
                f"--set {value!r}: {refused.sentence}; this verb will not write it on any row",
                steps=refused.steps,
                origin=_ORIGIN,
                detail={"set": value, **refused.detail},
            )
        if found.get(content_id, genre) != genre:
            raise refuse(
                "review-selection-invalid",
                f"--set names row {content_id} twice, as {found[content_id]!r} and "
                f"as {genre!r}",
                origin=_ORIGIN,
                detail={"content_id": content_id, "genres": [found[content_id], genre]},
            )
        found[content_id] = genre
    return found


def _payload(plan: suggest.SuggestPlan) -> dict[str, Any]:
    return plan_verbs.payload(
        plan,
        rows=plan.rows,
        band=plan.band,
        catalogue=plan.catalogue,
        outcomes=dict(plan.counts),
        groups=plan.groups(),
        **({"scope": _scope_shown(plan.scope)} if plan.scope is not None else {}),
    )


def _facts(plan: suggest.SuggestPlan) -> dict[str, Any]:
    """What the gate puts in front of the items: the groups and the counts."""
    facts: dict[str, Any] = {
        "rows": plan.rows,
        "band": plan.band,
        "groups": plan.groups(),
        "outcomes": dict(plan.counts),
    }
    if plan.unmatched:
        facts["unmatched"] = list(plan.unmatched)
    if plan.scope is not None:
        facts["scope"] = _scope_shown(plan.scope)
    return facts


def _scope_shown(scope: suggest.Scope) -> dict[str, Any]:
    shown: dict[str, Any] = {"named": list(scope.named), "playlists": len(scope.playlists)}
    if scope.passed:
        shown["passed"] = list(scope.passed)
    return shown


def _advisories(plan: suggest.SuggestPlan) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    left = sum(plan.counts[name] for name in suggest.LEFT)
    if left:
        found.append(warning(
            ROWS_LEFT,
            f"{left} row(s) with no genre were offered and are left as they "
            f"are ({counted(plan.counts, suggest.LEFT)}), each listed with its "
            f"votes; --band widens what is written, --set picks a genre for "
            f"one row, a split's included, and every one is offered again "
            f"next run",
        ))
    if plan.counts[suggest.FILE_HAS_GENRE]:
        found.append(warning(
            FILE_AHEAD,
            f"{plan.counts[suggest.FILE_HAS_GENRE]} row(s) carry no genre "
            f"and their file carries one, which tag rows writes onto the row",
        ))
    if plan.unread:
        found.append(warning(
            FILES_NOT_READ,
            f"{plan.unread} row(s) were not offered because their file's "
            f"genre could not be read ({counted(plan.counts, rows.UNREAD)}); a "
            f"volume that is not mounted reads as {rows.FILE_MISSING}",
        ))
    # A row unread only by a catalogue nobody asked (U244), and one another
    # catalogue answered (U322), are each said apart.
    unread = suggest.sort_unread(
        (item.content_id, item.catalogue) for item in plan.items if item.catalogue is not None
    )
    parts = []
    if unread.refused:
        parts.append(
            f"the catalogues could not be read for {len(unread.refused)} row(s), "
            f"{named(list(unread.refused))}, so those were suggested from the library "
            f"alone; a lookup nobody could read is kept for the day and asked "
            f"again on a later one"
        )
    if unread.partly:
        parts.append(
            f"{unread.partly_by} could not be read for {len(unread.partly)} row(s) "
            f"another catalogue answered, {named(list(unread.partly))}, so those "
            f"were suggested without it"
        )
    if unread.no_token:
        parts.append(
            f"Discogs was not asked about {len(unread.no_token)} row(s), "
            f"{named(list(unread.no_token))}, because no Discogs token is recorded, so "
            f"those were suggested from the library alone; once one is, the next run "
            f"asks it. To record it: {searchers.DISCOGS_LOGIN_STEPS}"
        )
    if unread.token_unusable:
        parts.append(
            f"Discogs was not read for {len(unread.token_unusable)} row(s), "
            f"{named(list(unread.token_unusable))}, because the recorded Discogs token "
            f"could not be used, so those were suggested without it; to record a new "
            f"one: {searchers.DISCOGS_LOGIN_STEPS}"
        )
    if parts:
        found.append(warning(CATALOGUE_UNREAD, "; ".join(parts)))
    if plan.unmatched:
        found.append(warning(
            UNMATCHED,
            f"--leave or --set named {named(list(plan.unmatched))}, and no "
            f"row with no genre on the row or the file has that content "
            f"identifier{' in the --playlist scope' if plan.scope else ''}, so "
            f"nothing was held or picked for it",
        ))
    return found


def _nothing(plan: suggest.SuggestPlan) -> dict[str, str]:
    return warning(
        NOTHING_TO_WRITE,
        f"no genre is to be written: {len(plan.items)} of {plan.rows} row(s) "
        f"carry no genre on the row or the file, and none has a suggestion at "
        f"or above {plan.band}",
    )


def _written(written: rows.Written) -> dict[str, str]:
    return warning(
        GENRES_WRITTEN,
        f"{written.written} row(s) and their files now carry the suggested "
        f"genre, and {written.read_back} read back from the database as "
        f"written, the genre and no other column; a restore of session "
        f"{written.session_id} undoes the rows and NOT the files, which keep "
        f"the genre, so tag rows would write it back onto a restored row",
    )


def read_plan(
    cfg: config.Config,
    declared,
    *,
    band: str,
    leave: list[str],
    chosen: dict[str, str],
    catalogue: bool,
    progress,
    scope: list[str] | None = None,
    ask: bool = True,
) -> suggest.SuggestPlan:
    """The plan over the library as it stands, through a handle opened to read.
    The one plan, the verb's and ``tag campaign``'s (U294); ``scope`` is the
    verb's ``--playlist``, resolved BEFORE THE TREE OR ANY CATALOGUE IS READ.
    ``ask`` is False for a rehearsal, which reads the kept answers alone (U1179)."""
    with plan_verbs.reading(cfg, _BLOCKED) as db:
        within = scope_of(db, scope) if scope else None
        # THE TREE, through its own read handle: the folder each row leaves (U1117).
        held = placements.read_placements(cfg, declared)
        options = {
            "band": band, "leave": list(leave), "chosen": chosen, "progress": progress,
            "held": held, "within": within,
        }
        if not catalogue:
            return suggest.plan_suggestions(cfg, db, declared, **options)
        with plan_verbs.kept(cfg, declared, ask=ask) as kept:
            return suggest.plan_suggestions(cfg, db, declared, catalogue=kept, **options)


def _write(cfg: config.Config, plan: suggest.SuggestPlan, *, files: bool = True):
    """Check the rows, then inside one session write the files and their rows:
    one handle opened to write before any file, so a running rekordbox refuses
    first, and the files written in the engine's ``narrow`` step. With ``files``
    False, a rehearsal on a copy (U1179), no file is written and every planned
    row is, as its file would take."""
    held: dict[str, suggest.FilesWritten] = {}

    def files_first(_whole: rows.RowsPlan, noting: file_steps.Noting) -> rows.RowsPlan:
        held["files"] = suggest.write_files(plan, noting=noting)
        return suggest.rows_plan(plan, held["files"].read_back)

    db = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
    try:
        written = rows.apply_rows(
            cfg,
            db,
            suggest.rows_plan(plan, (item.content_id for item in plan.writes)),
            analysis_roots=analysis_store.watch_roots(cfg),
            workflow=suggest.WORKFLOW,
            narrow=files_first if files else None,
            files=files,
        )
    finally:
        rb_writer.close_db(db)
    return held.get("files", suggest.FilesWritten()), written


def _unwritten(files: suggest.FilesWritten) -> str:
    """The files that did not take their genre, as one clause, or empty."""
    parts = []
    if files.moved:
        parts.append(f"{len(files.moved)} carried a genre by then: {named(list(files.moved))}")
    if files.failed:
        parts.append(f"{len(files.failed)} could not be written: {named(list(files.failed))}")
    if files.wrong:
        parts.append(f"{len(files.wrong)} do not read back: {named(list(files.wrong))}")
    if not parts:
        return ""
    return (
        "these row(s) were left without a genre on the row, because their file did "
        "not take it: " + "; ".join(parts)
    )


def _files_detail(files: suggest.FilesWritten) -> dict[str, list[str]]:
    return {"moved": list(files.moved), "failed": list(files.failed), "wrong": list(files.wrong)}


def _files_refusal(files: suggest.FilesWritten, written: rows.Written):
    """Refuse over the files that did not take their genre, after the rest landed."""
    return refuse(
        "tag-suggest-unwritten",
        f"{written.written} row(s) and their files were written, session "
        f"{written.session_id}; " + _unwritten(files),
        steps=(
            "check each named file can be written and is not open elsewhere",
            "run the verb again, which offers what is left",
        ),
        origin=_ORIGIN,
        detail={**_files_detail(files), "session": written.session_id},
    )


def _read_back(files: suggest.FilesWritten, written: rows.Written) -> None:
    """The row engine's read back, which outranks the files and keeps its reason,
    its sentence naming the files that did not take theirs too."""
    try:
        rows.assert_read_back(written)
    except CratekitError as exc:
        clause = _unwritten(files)
        if not clause:
            raise
        cause = exc.cause
        raise refuse(
            cause.reason,
            f"{cause.message}; and {clause}",
            remedy=cause.remediation.remedy,
            steps=cause.remediation.steps,
            origin=_ORIGIN,
            detail={**dict(cause.detail or {}), "files": _files_detail(files)},
        ) from exc


def apply_plan(
    cfg: config.Config, plan: suggest.SuggestPlan, *, files: bool = True
) -> rows.Written:
    """Write the files and then their rows, and refuse over what did not take:
    the read back first, then the files' own refusal. The one apply path, the
    verb's and ``tag campaign``'s (U294); ``files`` is False for a rehearsal
    alone (U1179)."""
    took, written = _write(cfg, plan, files=files)
    _read_back(took, written)
    if not took.clean:
        raise _files_refusal(took, written)
    return written


def _words(args, scope: list[str]) -> list[str]:
    """The verb with this run's own flags, which rehearse the plan they made."""
    return [
        "tag", "suggest", "--band", args.band,
        *rehearsed.flags("--leave", args.leave or ()),
        *rehearsed.flags("--set", args.pick or ()),
        *(["--catalogue"] if args.catalogue else []),
        *rehearsed.flags("--playlist", scope),
    ]


def _rehearse(
    ctx, cfg: config.Config, plan: suggest.SuggestPlan, data: dict[str, Any],
    stands: rehearsed.Standing,
) -> Envelope:
    """``--rehearse``: the rows written on a copy, no file given its genre."""

    def write(area_cfg: config.Config) -> dict[str, Any]:
        done = apply_plan(area_cfg, plan, files=False)
        return {
            "rows written": done.written, "rows read back": done.read_back,
            "files not written there": len(plan.writes),
        }

    return rehearsed.rehearse(
        ctx, cfg, stands, data, plan.writes, write=write, code=REHEARSED,
        said=lambda facts: f"{facts['rows written']} row(s) took their suggested genre there",
        nothing=_nothing(plan), advisories=_advisories(plan),
    )


def _approved(
    ctx, spec, cfg: config.Config, plan: suggest.SuggestPlan, stands: rehearsed.Standing
) -> rows.Written:
    """The approved plan written live once the rule lets it, and recorded as the verb's proof."""
    stands.assert_may_apply(ctx, spec)
    # A FILE THAT DOES NOT TAKE REFUSES inside the apply, so an answer is a whole plan.
    return stands.proven(ctx, apply_plan(cfg, plan), whole=True)


def tag_suggest(ctx) -> Envelope:
    """Suggest a genre for every row with none, ask, then write file and row."""
    cfg = load_config(("tagging.suggest_cli",))
    declared = active_taxonomy.load(cfg)
    spec = confirm_gate(ctx.entry, CONFIRM_GATE, origin=_ORIGIN)
    chosen = picks(list(getattr(ctx.args, "pick", None) or ()), declared)
    # BEFORE THE PLAN IS BUILT AND BEFORE THE GATE (R-733).
    session.assert_backup_acknowledged(cfg)

    args = ctx.args
    rehearsing = bool(getattr(args, "rehearse", False))
    scope = _scoped(ctx, [str(one) for one in getattr(args, "playlist", None) or ()])
    if scope and not getattr(args, "run", None):
        # KEPT ON THE RUN AT ITS FIRST PLAN, so a continue with no --playlist plans
        # the same scope, and a continue of a whole library run never keeps one.
        ctx.run.frozen[CONFIRM_GATE] = {"playlists": list(scope)}
    plan = read_plan(
        cfg,
        declared,
        band=args.band,
        leave=list(args.leave or ()),
        chosen=chosen,
        catalogue=bool(args.catalogue),
        progress=getattr(ctx, "progress", None),
        scope=scope,
        ask=not rehearsing,
    )
    data = _payload(plan)
    stands = rehearsed.standing(
        ctx, cfg, VERB, CONFIRM_GATE, _words(args, scope), digest=plan.digest,
        said=[
            f"{one.title or one.content_id}: no genre to {one.genre!r} on the file and the row"
            for one in plan.writes
        ],
    )
    if rehearsing:
        return _rehearse(ctx, cfg, plan, data, stands)
    if not stands.approved(ctx, spec, data, _facts(plan)):
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=_advisories(plan))

    return plan_verbs.applied(
        ctx,
        plan,
        data,
        _advisories,
        nothing=_nothing,
        apply=lambda: _approved(ctx, spec, cfg, plan, stands),
        said=_written,
    )


__all__ = [
    "CATALOGUE_UNREAD", "CONFIRM_GATE", "FILES_NOT_READ", "FILE_AHEAD", "GENRES_WRITTEN",
    "NOTHING_TO_WRITE", "REHEARSED", "ROWS_LEFT", "UNMATCHED", "VERB", "apply_plan", "build", "picks", "read_plan",
    "scope_of", "tag_suggest",
]
