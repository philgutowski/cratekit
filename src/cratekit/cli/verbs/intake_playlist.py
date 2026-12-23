"""``crate intake playlist``, with ``--as-pass``: one account playlist as a pass of one (U1184).

The shell of the verb. The listing, the job and its worker are
:mod:`cratekit.intake.cli`'s, and everything but ``--as-pass`` is handed to it
unchanged; the shell is here since the pass is
:mod:`cratekit.cli.sync_land`'s, a layer above the intake's.

``--as-pass`` IS ``crate sync land --only REF`` (U1167), whole: the run becomes
that verb's before a step runs, so its record, its envelope and every way on it
prints are the pass's, and no hand job is queued. What the filter refuses is
refused with its own reason and steps, with the hand route added where that
route can take the playlist.

A playlist queued by hand says what that job costs: it holds the playlist from
a pass of one, so its envelope names ``--as-pass`` and how to let it go.
"""

from __future__ import annotations

import argparse
import dataclasses
import shlex
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any

from cratekit.cli import registry
from cratekit.cli.output import Envelope
from cratekit.core import jobs
from cratekit.core.cause import CratekitError, rebuilt, refuse
from cratekit.intake import cli as intake_cli

if TYPE_CHECKING:  # pragma: no cover
    from cratekit.cli import Context

#: The flag that takes the one playlist named as a pass of one.
AS_PASS_FLAG = "--as-pass"

#: The verb the flag hands its run to.
PASS_VERB = "sync.land"

#: The line a job queued by hand carries, naming the other route and the hold.
BY_HAND = "intake-playlist-by-hand"

#: The job worker's command line, the intake module's own.
playlist_argv = intake_cli.playlist_argv

_ORIGIN = ("cli", "intake_playlist")


def build(parser: argparse.ArgumentParser, entry: registry.Entry) -> None:
    """The intake module's arguments, and the flag beside them."""
    intake_cli.build_playlist(parser, entry)
    # Read so that a second playlist is refused by name, never as a stray word.
    parser.add_argument("more", nargs="*", default=[], help=argparse.SUPPRESS)
    parser.add_argument(
        AS_PASS_FLAG,
        action="store_true",
        dest="as_pass",
        help=(
            "take this one new account playlist as a sync pass of one, the whole of "
            "crate sync land --only: it lands with its INBOX playlist, twin and mark, "
            "stopping at the landing's gate, and no job is queued by hand"
        ),
    )
    parser.set_defaults(_handler=intake_playlist)


def _typed(reference: str, *flags: str) -> str:
    """This verb over ``reference``, as a person types it."""
    return shlex.join(["crate", "intake", "playlist", reference, *flags])


def _refused(message: str, *steps: str, **detail: Any) -> CratekitError:
    from cratekit.sync import playlists  # noqa: PLC0415 - one module's reason

    return refuse(
        playlists.ONLY_REFUSED,
        f"{message}; nothing was queued",
        steps=steps,
        origin=_ORIGIN,
        detail=detail,
    )


def _one_or_refuse(named: Sequence[str], job_id: str | None) -> str:
    """The one playlist ``--as-pass`` takes, or the refusal of what it does not."""
    if any(intake_cli.is_favorites(one) for one in named):
        raise _refused(
            f"{AS_PASS_FLAG} takes one account playlist, and favorites is the account's "
            f"hearts, which a pass of one does not plan",
            f"queue the hearts by hand: {_typed(intake_cli.FAVORITES)}",
            named=list(named),
        )
    if job_id:
        raise _refused(
            f"{AS_PASS_FLAG} starts a pass of its own, and job {job_id} is one already "
            f"queued, so the two cannot be given together",
            f"continue the job: {shlex.join(['crate', 'intake', 'playlist', '--job', job_id])}",
            f"or take a playlist as a pass, without --job: "
            f"{_typed(named[0] if named else 'PLAYLIST', AS_PASS_FLAG)}",
            named=list(named), job_id=job_id,
        )
    if not named:
        raise _refused(
            f"{AS_PASS_FLAG} names no playlist to take",
            "name one account playlist by its URL, its id or its exact name: "
            + _typed("PLAYLIST", AS_PASS_FLAG),
        )
    if len(named) > 1:
        several = ["crate", "sync", "land"]
        for one in named:
            several += ["--only", one]
        raise _refused(
            f"{AS_PASS_FLAG} takes one playlist, and {len(named)} were named: "
            + ", ".join(repr(one) for one in named),
            f"take them together in one pass: {shlex.join(several)}",
            named=list(named),
        )
    return named[0]


def _by_hand(detail: Mapping[str, Any]) -> list[str]:
    """The steps a refusal by the pass's filter gains, read off what it refused.

    THE HAND ROUTE LISTS ANY PLAYLIST THE PROVIDER ANSWERS FOR, so it is named
    except where it would take nothing or take the same tracks twice: one that
    lists nothing or could not be read, the hearts' placeholder, one an open
    job holds, and one a pass already took, whose way on the refusal names.
    By identifier, since that route reads no account name.
    """
    from cratekit.label import catalogue  # noqa: PLC0415 - labels is toggleable
    from cratekit.sync.playlists import Excluded  # noqa: PLC0415 - one module's reasons

    never = {
        str(one)
        for one in (
            Excluded.EMPTY, Excluded.UNREADABLE, Excluded.PLACEHOLDER, Excluded.IN_FLIGHT,
        )
    }
    steps: list[str] = []
    takes: list[str] = []
    for playlist_id, one in (detail.get("refused") or {}).items():
        reason = str(one.get("reason") or "")
        if reason not in never and not one.get("pass_run"):
            takes.append(str(playlist_id))
    for text in detail.get("unknown") or ():
        try:
            takes.append(catalogue.playlist_id(str(text)))
        except catalogue.PlaylistReferenceInvalid:
            continue
    for ids in (detail.get("shared") or {}).values():
        steps.append(
            "name one by its id: " + ", or ".join(_typed(str(one), AS_PASS_FLAG) for one in ids)
        )
        takes += [str(one) for one in ids]
    if takes:
        steps.append(
            "or take its tracks by hand, with no INBOX playlist, twin or mark of a pass: "
            + ", or ".join(_typed(one) for one in takes)
        )
    return steps


def _as_pass(ctx: Context, reference: str) -> Envelope:
    """``crate sync land --only REFERENCE`` in this run, which becomes that verb's."""
    from cratekit.cli import sync_land  # noqa: PLC0415 - only the flag loads the pass
    from cratekit.sync import playlists  # noqa: PLC0415 - one module's reason

    parser = argparse.ArgumentParser(add_help=False)
    entry = registry.entry(PASS_VERB)
    sync_land.build(parser, entry)
    # THE RECORD IS THE PASS'S, or --pass-run would not know this run as one.
    ctx.run.verb = entry.name
    ctx.run.argv = (*entry.path, sync_land.ONLY_FLAG, reference)
    progress = ctx.progress
    if progress is not None and getattr(progress, "events", False):
        progress = progress.beside(entry.name)
        progress.run_id = ctx.run.run_id
    passed = dataclasses.replace(
        ctx,
        entry=entry,
        args=parser.parse_args([f"{sync_land.ONLY_FLAG}={reference}"]),
        progress=progress,
    )
    try:
        return sync_land.sync_land(passed)
    except CratekitError as exc:
        cause = exc.cause
        if cause.reason != playlists.ONLY_REFUSED:
            raise
        steps = (
            *cause.remediation.steps,
            *_by_hand(cause.detail or {}),
            f"{AS_PASS_FLAG} runs crate sync land --only, the --only these steps name",
        )
        raise rebuilt(
            exc,
            dataclasses.replace(
                cause, remediation=dataclasses.replace(cause.remediation, steps=steps)
            ),
        ) from None


def _with_the_other_route(envelope: Envelope, reference: str) -> Envelope:
    """``envelope`` with the line a playlist queued by hand carries, or as it came.

    Only for a job this run queued over a playlist the account may list as its
    own: a pass takes no other, so somebody else's is told nothing.
    """
    data = envelope.data
    job_id = str(data.get("job_id") or "")
    if data.get("state") != str(jobs.JobState.QUEUED) or not job_id:
        return envelope
    with jobs.open_store() as store:
        payload = jobs.get(store, job_id).payload or {}
    unread = any(one.get("code") == intake_cli.PLAYLIST_UNNAMED for one in envelope.warnings)
    if not payload.get(intake_cli.PLAYLIST_NAME) and not unread:
        return envelope
    line = {
        "code": BY_HAND,
        "message": (
            f"queued by hand, so its INBOX playlist, twin and mark each take a step of "
            f"their own; a new account playlist lands with all three as a pass of one, "
            f"{_typed(reference, AS_PASS_FLAG)}. Job {job_id} now holds this playlist from "
            f"that pass, and once it has run no pass takes it, so to go that way "
            f"cancel it first: crate job cancel {job_id}"
        ),
    }
    return dataclasses.replace(envelope, warnings=(*envelope.warnings, line))


def intake_playlist(ctx: Context) -> Envelope:
    """The playlist as a pass of one with ``--as-pass``, else the intake module's verb."""
    more = [str(one) for one in getattr(ctx.args, "more", None) or ()]
    given = ctx.args.source
    if getattr(ctx.args, "as_pass", False):
        named = [one for one in (str(given or "").strip(), *(m.strip() for m in more)) if one]
        return _as_pass(ctx, _one_or_refuse(named, ctx.args.job))
    if more:
        raise _refused(
            f"crate intake playlist takes one playlist, and {1 + len(more)} were named",
            *(f"queue {one!r} on its own: {_typed(one)}" for one in (str(given), *more)),
        )
    envelope = intake_cli.intake_playlist(ctx)
    if ctx.args.job or intake_cli.is_favorites(str(given)):
        return envelope
    return _with_the_other_route(envelope, str(given).strip())


__all__ = [
    "AS_PASS_FLAG",
    "BY_HAND",
    "PASS_VERB",
    "build",
    "intake_playlist",
    "playlist_argv",
]
