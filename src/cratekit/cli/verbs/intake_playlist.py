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

#: The key the playlist jobs of both routes are queued under.
HANDLER = "intake.playlist"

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
    # REF may follow the flag too, so one after it is read, never a stray word.
    parser.add_argument(
        AS_PASS_FLAG,
        nargs="?",
        const=True,
        default=False,
        dest="as_pass",
        metavar="REF",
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


def _listable(text: str) -> bool:
    """Whether the hand route can read ``text``: the hearts, a playlist URL or an identifier."""
    from cratekit.label import catalogue  # noqa: PLC0415 - labels is toggleable

    if intake_cli.is_favorites(text):
        return True
    try:
        catalogue.playlist_id(text)
    except catalogue.PlaylistReferenceInvalid:
        return False
    return True


def _one_name(named: Sequence[str]) -> list[str]:
    """The step for several words that may be one account name typed without quotes."""
    if any(_listable(one) or " " in one for one in named):
        return []
    return [f"or, if they are one name, quote it: {_typed(' '.join(named), AS_PASS_FLAG)}"]


def _one_or_refuse(named: Sequence[str], job_id: str | None, *, flagged: bool = False) -> str:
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
            # A word given to the flag has lost its place, so no name is rebuilt.
            *([] if flagged else _one_name(named)),
            named=list(named),
        )
    return named[0]


def _by_hand(detail: Mapping[str, Any]) -> list[str]:
    """The steps a refusal by the pass's filter gains, read off what it refused.

    THE HAND ROUTE LISTS ANY PLAYLIST THE PROVIDER ANSWERS FOR, so it is named
    except where it would take nothing or take the same tracks twice: one that
    lists nothing or could not be read, the hearts' placeholder, one an open
    job holds whatever else refused it, one a pass took, whose way on the
    refusal names, and one whose pair was released, whose own step names this
    route already (U1211). By identifier, since that route reads no account name.
    """
    from cratekit.sync.playlists import Excluded  # noqa: PLC0415 - one module's reasons

    refused = {
        str(one): str(said.get("reason") or "")
        for one, said in (detail.get("refused") or {}).items()
    }
    shared = [str(one) for ids in (detail.get("shared") or {}).values() for one in ids]
    reasons = {**refused, **{one: "" for one in shared}, **(detail.get("shared_reasons") or {})}
    never = {
        str(one)
        for one in (
            Excluded.EMPTY, Excluded.UNREADABLE, Excluded.PLACEHOLDER, Excluded.RELEASED,
        )
    }
    # One the account does not list, where it was named by what that route reads.
    theirs = [_identity(one) for one in detail.get("unknown") or () if _listable(str(one))]
    held, by_a_pass = _jobs_over() if reasons or theirs else (frozenset(), frozenset())
    steps: list[str] = []
    if shared:
        # The new ones, or every one, each to be told its own way on, when none is.
        ways = [one for one in shared if not reasons[one]] or shared
        steps.append(
            "name one by its id: " + ", or ".join(_typed(one, AS_PASS_FLAG) for one in ways)
        )
    takes = [
        identity
        for identity, reason in reasons.items()
        if reason not in never
        and identity not in held
        and not (reason == Excluded.RECORDED and identity in by_a_pass)
    ]
    takes += [one for one in theirs if one not in held]
    if takes:
        steps.append(
            "or take its tracks by hand, with no INBOX playlist, twin or mark of a pass: "
            + ", or ".join(_typed(one) for one in takes)
        )
    return steps


def _identity(text: str) -> str:
    from cratekit.label import catalogue  # noqa: PLC0415 - labels is toggleable

    return catalogue.playlist_id(str(text))


def _jobs_over() -> tuple[frozenset[str], frozenset[str]]:
    """The playlists an open intake job holds, and those a pass's finished job took."""
    from cratekit.core import config  # noqa: PLC0415 - read only for a refusal
    from cratekit.sync import playlists  # noqa: PLC0415 - one module's reading

    with jobs.open_store() as store:
        return playlists.jobs_over(store, config.load(), handler_key=HANDLER)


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
    if ctx.progress is not None:
        # Its events too, the last one the dispatcher writes included.
        ctx.progress.verb = entry.name
    passed = dataclasses.replace(
        ctx,
        entry=entry,
        args=parser.parse_args([f"{sync_land.ONLY_FLAG}={reference}"]),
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

    ONLY WHERE THE LINE IS TRUE: for a job this run queued over a playlist on
    the account that nothing but that job keeps from a pass, by the pass's own
    rule. What cannot be read is said to be unread, since the job is queued
    and refusing over it now would hide that.
    """
    from cratekit.core import config  # noqa: PLC0415 - read only once a job is queued
    from cratekit.sync import cli as sync_cli  # noqa: PLC0415 - one module's rule

    data = envelope.data
    job_id = str(data.get("job_id") or "")
    if data.get("state") != str(jobs.JobState.QUEUED) or not job_id:
        return envelope
    unread = any(one.get("code") == intake_cli.PLAYLIST_UNNAMED for one in envelope.warnings)
    with jobs.open_store() as store:
        job = jobs.get(store, job_id)
        name = str((job.payload or {}).get(intake_cli.PLAYLIST_NAME) or "")
        if not name and not unread:
            return envelope
        try:
            if sync_cli.kept_from_a_pass(store, config.load(), job, name=name) is not None:
                return envelope
        except (CratekitError, OSError):
            unread = True
    lands = (
        f"lands with all three as a pass of one, {_typed(reference, AS_PASS_FLAG)}. "
    )
    line = {
        "code": BY_HAND,
        "message": (
            "queued by hand, so its INBOX playlist, twin and mark each take a step of "
            "their own; "
            + (
                "whether it is a new playlist on your account could not be read, and one that is "
                if unread
                else "a new account playlist "
            )
            + lands
            + f"Job {job_id} now holds this playlist from that pass, and once it has run "
            f"no pass takes it, so to go that way cancel it first: crate job cancel {job_id}"
        ),
    }
    return dataclasses.replace(envelope, warnings=(*envelope.warnings, line))


def intake_playlist(ctx: Context) -> Envelope:
    """The playlist as a pass of one with ``--as-pass``, else the intake module's verb."""
    more = [str(one) for one in getattr(ctx.args, "more", None) or ()]
    given = ctx.args.source
    flag = getattr(ctx.args, "as_pass", False)
    if flag is not False:
        words = (str(given or ""), *more, "" if flag is True else str(flag))
        named = [one.strip() for one in words if one.strip()]
        return _as_pass(ctx, _one_or_refuse(named, ctx.args.job, flagged=flag is not True))
    if more:
        named = [str(given), *more]
        raise _refused(
            f"crate intake playlist takes one playlist, and {len(named)} were named",
            *(f"queue {one!r} on its own: {_typed(one)}" for one in named if _listable(one)),
            *(
                f"take {one!r}, an account name, as a pass: {_typed(one, AS_PASS_FLAG)}"
                for one in named
                if not _listable(one)
            ),
            *_one_name(named),
            named=named,
        )
    envelope = intake_cli.intake_playlist(ctx)
    if ctx.args.job or intake_cli.is_favorites(str(given)):
        return envelope
    return _with_the_other_route(envelope, str(given).strip())


__all__ = [
    "AS_PASS_FLAG",
    "BY_HAND",
    "HANDLER",
    "PASS_VERB",
    "build",
    "intake_playlist",
    "playlist_argv",
]
