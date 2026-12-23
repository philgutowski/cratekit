"""``crate sync removed``: each downloaded track taken off its playlist on the account (U287).

The rules are :mod:`cratekit.sync.removed`'s; this is the order a person meets them in:

* the session log is read once, before anything is opened or asked;
* the database is read on a disposable copy, never the live file;
* the not found record is read before the account is asked, so an unreadable
  one refuses first (U320), and so is the record of what earlier runs kept
  as the service's edit (R-2653);
* the account is asked only when something was downloaded, and the other
  synced playlists and hearts only once a removal is found; the record is
  then written once;
* each synced playlist read whole is kept (R-1716, :mod:`cratekit.sync.removed_kept`),
  so a run the call ceiling or the hour's line stops is continued by running
  it again, which reads only what is left and any playlist the account's
  listing shows written since;
* once a row would be offered, each is read once more and asked about past its
  start, since an old list lacks a track put on it since (R-3008), and the plan is
  taken again where that changed what one holds;
* a row every other answer offers is asked last whether the service took it
  off, not a person (R-2650): the account is opened at the first question,
  each release asked once, and every row kept so is named in the warnings
  ``sync-removed-relinked`` and ``sync-removed-withdrawn`` and on the gate;
* each release kept on the catalogue's own answer is recorded once the plan
  is read, before the gate, whatever it is answered, and kept unasked on
  every later run, named since then (R-2653); the record lets an entry go
  once a playlist it was taken off lists it again;
* a plan that offers nothing ends there, writing nothing;
* otherwise the backup acknowledgment, then the gate ``sync.removed.confirm``
  over the digested plan (U288, R-1830);
* only ``apply`` opens the database to write, where the engine replans and
  refuses ``decision-stale`` on any change. No file is touched; ``crate delete
  review`` offers them later from the session record.

ON THE REHEARSAL RULE, ALWAYS REHEARSED (U1178): every removal changes what
the collection holds, so the rule requires a rehearsal of every plan that
writes. The gate shows ``plan writes``, ``rehearsal requirement`` and
``rehearsal_verdict``, and an apply with no equal rehearsal of today's write
code is refused ``rehearsal-required`` for every actor before the database is
opened to write. The gate's plan is frozen on its run (its digest and every
offered row), so ``crate --run RUN sync removed --rehearse`` takes those rows
out of a copy's collection through the one removal path, with no account
call and no live record written, and keeps the rehearsal under the gate's
digest; an apply over it that reads back proves the verb.

``--retire`` (U320) reads every synced playlist the held reads do not hold,
lists each unlisted one whose id answered not found at the gate
``sync.removed.retire``, and writes the not found record only on ``retire``;
the held reads are written as it reads. It makes no removal plan.

Layer: modules. It names :mod:`cratekit.cli.output` and nothing else from the
command-line layer, for the reason ``adopt.apply_cli`` gives.
"""

from __future__ import annotations

import dataclasses
import shlex
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from cratekit.cli.output import Envelope, approving_actor, digest_of
from cratekit.core import (
    active_taxonomy,
    analysis_store,
    config,
    jobs,
    rb_writer,
    session,
    tree_registry,
)
from cratekit.core.cause import Cause, Outcome, refuse
from cratekit.intake import rehearsal_rule, rehearsal_verbs
from cratekit.sync import cli as sync_cli
from cratekit.sync import removed, removed_kept, removed_withdrawn, unavailable

_ORIGIN = ("sync", "removed_cli")

#: Nothing is offered, since a synced playlist was not read whole.
PARTIAL = "sync-removed-partial"

#: A downloaded playlist the account no longer lists.
GONE = "sync-removed-playlist-gone"

#: Session records that could not be read, so what a landing made may be unnamed.
RECORDS_UNREADABLE = "sync-removed-records-unreadable"

#: The explicit gate a removal from the collection is asked behind (U288).
CONFIRM_GATE = "sync.removed.confirm"

#: What the apply took out of the collection, read back.
APPLIED = "sync-removed-applied"

#: The hearts listed short only by what the provider withholds, read whole (U320).
HEARTS_WITHHELD = "sync-removed-hearts-withheld"

#: A synced playlist the account answered not found for, not yet retired (U320).
UNAVAILABLE = "sync-removed-playlist-unavailable"

#: A synced playlist retired by the record, which holds nothing and stops nothing (U320).
RETIRED = "sync-removed-playlist-retired"

#: The explicit gate a person retires a playlist the account answered not found for behind (U320).
RETIRE_GATE = "sync.removed.retire"

#: What ``--retire`` retired.
RETIRED_NOW = "sync-removed-retired-now"

#: The command that retires them now. It reads every synced playlist the
#: held reads do not hold, two calls or more each, so a first one on a large
#: account needs raised ceilings, or runs again until it finishes (R-1716).
RETIRE_COMMAND = "crate --calls N --calls-per-hour M sync removed --retire"

#: R-2650. Removed rows kept since a playlist lists their ISRC again under a
#: new release, and those the catalogue no longer offers or could not say.
RELINKED = "sync-removed-relinked"
WITHDRAWN = "sync-removed-withdrawn"

#: U1178. The verb on the rehearsal rule, as its records and refusals name it;
#: a refusal names the command that rehearses its own run (:func:`_verb`).
VERB = rehearsal_verbs.Verb(
    name="sync removed", rehearse="crate --run RUN sync removed --rehearse"
)

#: The verb's own words, for a command line named when the run kept none.
VERB_PATH = ("sync", "removed")

#: What ``--rehearse`` rehearsed, and what it found nothing to rehearse in.
REHEARSED = "sync-removed-rehearsed"
NOTHING_REHEARSED = "sync-removed-nothing-rehearsed"

#: The keys of what the gate's plan froze on its run (U1111): its digest and
#: each offered row by its content id, with what the record says of it.
FROZEN_DIGEST = "digest"
FROZEN_ROWS = "rows"


def build_removed(parser, entry) -> None:
    del entry
    # --retire WRITES NO DATABASE ROW, so it is never rehearsed (U1178).
    either = parser.add_mutually_exclusive_group()
    either.add_argument(
        "--retire",
        action="store_true",
        help=(
            "read every synced playlist the held reads do not hold, list each one the "
            "account no longer lists whose id answered not found, and retire them behind "
            "the explicit gate sync.removed.retire, so they stop holding back every "
            "removal; writes Cratekit's own records only, the held reads as it reads, "
            "never the account or the database"
        ),
    )
    either.add_argument(
        "--rehearse",
        action="store_true",
        help=(
            "rehearse the removal the gate sync.removed.confirm of this run showed instead "
            "of asking to apply it, given with --run: take the offered rows out of a copy "
            "of the database in a scratch area of the run's own, read it back, check the "
            "copy, record the plan's digest and remove the area; asks the account nothing "
            "and writes nothing in the library or Cratekit's records of it. Every apply "
            "needs an equal rehearsal of today's code"
        ),
    )
    parser.set_defaults(_handler=sync_removed)


def payload(plan: removed.RemovedPlan) -> dict[str, Any]:
    """The plan as the envelope carries it, every answer, then each playlist not read whole."""
    items: list[dict[str, Any]] = [{"action": one.answer, **one.identity()} for one in plan.answers]
    items.extend(
        {"action": "playlist", **one.identity()}
        for one in plan.listings
        if one.state != removed.READ
    )
    return {
        "digest": plan.digest,
        "items": items,
        "totals": {
            "count": len(plan.answers),
            removed.OFFERED: plan.count(removed.OFFERED),
            removed.KEPT: plan.count(removed.KEPT),
            removed.LEFT: plan.count(removed.LEFT),
            "playlists read": sum(1 for one in plan.listings if one.state == removed.READ),
            "playlists not read whole": sum(
                1 for one in plan.listings if one.state in removed.NOT_WHOLE
            ),
            "playlists gone": sum(1 for one in plan.listings if one.state == removed.GONE),
            "playlists retired": sum(1 for one in plan.listings if one.state == removed.RETIRED),
            "memberships renumbered": plan.renumbered,
            "partial": plan.partial,
        },
        "chunk": None,
    }


def warnings_of(
    plan: removed.RemovedPlan, offers: removed.Offers | None = None
) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    if plan.partial:
        named = "; ".join(
            f"{one.name or one.account} ({one.state}: {one.why})"
            for one in plan.listings
            if one.state in removed.NOT_WHOLE
        )
        found.append(
            {
                "code": PARTIAL,
                "message": (
                    f"nothing is offered, since a synced playlist was not read whole and "
                    f"whether a removed track is still on it cannot be answered: {named}"
                ),
            }
        )
    gone = [one for one in plan.listings if one.state == removed.GONE]
    if gone:
        found.append(
            {
                "code": GONE,
                "message": (
                    f"{len(gone)} synced playlist(s) the account no longer lists, so none "
                    f"of their tracks is offered: "
                    + ", ".join(one.account for one in gone)
                ),
            }
        )
    withheld = [one for one in plan.listings if one.state == removed.WITHHELD]
    if withheld:
        found.append(
            {
                "code": HEARTS_WITHHELD,
                "message": f"{withheld[0].name}: {withheld[0].why}",
            }
        )
    seen = [
        one
        for one in plan.listings
        if one.noted is not None and not one.noted.is_retired
    ]
    if seen:
        found.append(
            {
                "code": UNAVAILABLE,
                "message": (
                    f"{len(seen)} synced playlist(s) the account no longer lists whose id "
                    f"answered not found: "
                    + "; ".join(
                        f"{one.account}"
                        + (f" ({one.name})" if one.name else "")
                        + f", seen unavailable on {one.noted.seen()}"
                        for one in seen
                        if one.noted is not None
                    )
                    + f". Each is retired by itself once it answers not found again a "
                    f"day after it first did, or now with `{RETIRE_COMMAND}`, behind the "
                    f"explicit gate {RETIRE_GATE}"
                ),
            }
        )
    retired = [one for one in plan.listings if one.state == removed.RETIRED]
    if retired:
        found.append(
            {
                "code": RETIRED,
                "message": (
                    f"{len(retired)} synced playlist(s) retired, holding nothing and "
                    f"stopping nothing: "
                    + "; ".join(
                        f"{one.account}" + (f" ({one.name})" if one.name else "") + f", {one.why}"
                        for one in retired
                    )
                ),
            }
        )
    if plan.unreadable:
        found.append(
            {
                "code": RECORDS_UNREADABLE,
                "message": (
                    f"{plan.unreadable} session record(s) could not be read, so a "
                    f"playlist a landing downloaded or the folder it filed into may be "
                    f"unknown here; a row that needed one is kept or left out, never "
                    f"offered on its account"
                ),
            }
        )
    return [*found, *_by_the_service(plan, offers)]


def _by_the_service(
    plan: removed.RemovedPlan, offers: removed.Offers | None
) -> list[dict[str, str]]:
    """The warnings naming each row kept since the service took it off (R-2650)."""
    relinked = [one for one in plan.answers if one.why == removed.RELINKED]
    withdrawn = [
        one for one in plan.answers if one.why in (removed.WITHDRAWN, removed.OFFER_UNTOLD)
    ]
    found: list[dict[str, str]] = []
    if relinked:
        found.append(
            {
                "code": RELINKED,
                "message": (
                    f"{len(relinked)} removed track(s) kept, since a playlist they were "
                    f"taken off lists the same recording again under a new release: "
                    + "; ".join(
                        f"{one.artist} - {one.title}, on {', '.join(one.kept_by)}"
                        for one in relinked
                    )
                ),
            }
        )
    if withdrawn:
        failed = offers.failed if offers is not None else ""
        found.append(
            {
                "code": WITHDRAWN,
                "message": (
                    f"{len(withdrawn)} removed track(s) kept, since the catalogue no longer "
                    f"offers them or could not say, so no person is known to have taken "
                    f"them off: "
                    + "; ".join(
                        f"{one.artist} - {one.title} ({one.why}{_since(one)})" for one in withdrawn
                    )
                    + (f". The catalogue could not be asked: {failed}" if failed else "")
                ),
            }
        )
    return found


def _since(one: removed.Answer) -> str:
    """How a row kept since an earlier run is named (R-2653), or nothing."""
    if not one.since:
        return ""
    return f", kept since a run on {unavailable.day(one.since)}, not asked again"


def facts(
    plan: removed.RemovedPlan,
    kept: removed_kept.SyncedReads | None = None,
    synced: tuple[str, ...] = (),
) -> dict[str, Any]:
    """What the gate puts in front of the items: each offered row, then what is written.

    A plan that took any synced playlist from held reads says so (R-1716), so
    the person answering knows how old what it rests on may be.
    """
    held = (
        {"held reads": kept.from_held(synced)} if kept is not None and kept.used else {}
    )
    return {
        **held,
        "offered": [
            f"{one.artist} - {one.title}, taken off {', '.join(one.removed_from)}: {one.file}"
            for one in plan.offered
        ],
        **_kept_by_the_service(plan),
        "kept or left": len(plan.answers) - len(plan.offered),
        "memberships renumbered": plan.renumbered,
        "writes": (
            "each offered row out of the rekordbox collection, with every membership, "
            "cue, history entry, analysis file row, mixer row and live My Tag link naming "
            "it (the My Tag values and a link already marked removed left), as "
            "rekordbox's Remove from Collection does, and the tracks after it in each "
            "playlist it left moved up one place for each removed track before them, as "
            "rekordbox numbers them; no other "
            "row, no playlist row and no file. crate delete review then offers each file "
            "to the Trash"
        ),
    }


def _kept_by_the_service(plan: removed.RemovedPlan) -> dict[str, list[str]]:
    """Each row kept since the service took it off, named on the gate when any (R-2650)."""
    kept = [
        f"{one.artist} - {one.title}, taken off {', '.join(one.removed_from)}: "
        f"{one.why}{_since(one)}"
        for one in plan.answers
        if one.why in removed.BY_THE_SERVICE
    ]
    return {"kept, the service's edit": kept} if kept else {}


def _gate(entry, name: str = CONFIRM_GATE) -> Any:
    for spec in entry.gates:
        if spec.name == name:
            return spec
    raise LookupError(f"{entry.name} declares no {name} gate")


def _stopped(cause: Cause, kept: removed_kept.SyncedReads) -> Cause:
    """A park met while reading, said with how many synced playlists the store now holds (R-1716).

    COUNTED FROM THE STORE, whatever run read them, so a park before any read
    still says what the next run will not read again. The reason stands, so
    the dispatcher still reads it as the ceiling's or the hour's and names the
    command that continues.
    """
    standing = 0 if kept.unkept else kept.standing()
    if kept.unkept:
        said = (
            f"; the {len(kept.kept)} synced playlist(s) read whole on this run could not "
            f"be held ({kept.unkept}), so running it again reads them again"
        )
    else:
        said = (
            f"; {standing} synced playlist(s) read whole are held, {len(kept.kept)} of them "
            f"read on this run, each for {removed_kept.hours(removed_kept.HELD_FOR)} after "
            f"its read while the account lists it unchanged, so running crate sync "
            f"removed again, with or without a higher ceiling, reads only the rest; "
            f"nothing is offered from a run stopped part way"
        )
    if kept.asking:
        said += (
            f"; a row would be offered, so each is read once more to ask whether its list "
            f"is from before a change, {len(kept.asking)} of them still to ask"
        )
    return dataclasses.replace(
        cause, message=f"{cause.message}{said}", detail={**dict(cause.detail or {}), "kept": standing}
    )


def _read_synced(
    cfg, found, *, every: bool, record_now: bool = True,
    offers_a_row: Callable[[dict[str, removed.Listing]], bool] | None = None,
) -> tuple[dict[str, removed.Listing], removed_kept.SyncedReads | None]:
    """The account's reads, recorded in the not found record (U320), and the held reads.

    The downloaded playlists first; the rest and the hearts only once a removal
    is found, or with ``every``. The record is read before any call, so an
    unreadable one costs none, and written after them, before any plan, unless ``record_now`` is
    false, so that ``--retire``'s abort writes nothing to it. Each playlist read
    whole is kept as it goes (R-1716), and the store is written on the way out
    whatever stops the run. ``offers_a_row`` says whether a plan over the reads would
    offer one, and only then is each asked about past its start (R-3008).
    """
    record = unavailable.UnavailableRecord(cfg)
    sightings = record.read()
    moment = unavailable.now()
    reads: dict[str, removed.Listing] = {}
    if not found and not every:
        return reads, None
    from cratekit.label import catalogue

    account = catalogue.resolve(cfg)
    kept = removed_kept.SyncedReads(cfg, moment)

    def offers(reads: dict[str, removed.Listing]) -> bool:
        # RECORDED BEFORE THE PLAN, which can refuse, as what a run saw stands whatever it plans.
        if record_now:
            record.update(removed.noted(reads))
        return offers_a_row is not None and offers_a_row(reads)

    try:
        reads = _read_through(
            cfg, account, found, every=every, kept=kept, sightings=sightings, moment=moment,
            offers_a_row=offers,
        )
    except jobs.Parked as exc:
        kept.flush()
        raise jobs.Parked(_stopped(exc.cause, kept)) from exc
    finally:
        kept.flush()
    if record_now:
        record.update(removed.noted(reads))
    return reads, kept


def _read_through(
    cfg, account, found, *, every: bool, kept: removed_kept.SyncedReads, sightings, moment,
    offers_a_row: Callable[[dict[str, removed.Listing]], bool],
) -> dict[str, removed.Listing]:
    """:func:`_read_synced`'s reads, each playlist through ``kept``."""
    from cratekit.modules.outbound import pairs

    listed = removed.account_listing(account)
    recorded = removed.recorded_contents(cfg)
    # WHAT CRATEKIT CALLS EACH ONE, so an unlisted playlist is still named;
    # the pair store's names join once it is read, below.
    names = {one.account: one.name for one in found if one.name}
    asked = {
        "sightings": sightings,
        "moment": moment,
        "listed": listed,
        "recorded": recorded,
        "names": names,
        "kept": kept,
        "expected": removed.recorded_refs(found),
    }
    reads = removed.read_account(account, [one.account for one in found], **asked)
    if every or removed.removals(found, reads):
        paired = pairs.PairStore(cfg).all()
        names.update(
            {key: one.name for key, one in paired.items() if one.name and key not in names}
        )
        others = [
            one
            for one in removed.synced(
                cfg,
                found,
                paired=frozenset(paired),
                swept_now=removed.job_playlists(cfg),
                listed=listed,
            )
            if one not in reads
        ]
        reads.update(removed.read_account(account, others, **asked))
        if not every:
            reads[removed.HEARTS] = removed.read_hearts(account)
        if offers_a_row(reads):
            # "ON NO OTHER SYNCED PLAYLIST" IS READ OFF EVERY ONE, and an old list as long
            # as its count lacks a track put on since with nothing to say so (R-3008).
            unasked = [
                one for one, listing in reads.items()
                if one != removed.HEARTS and listing.state == removed.READ and not listing.asked
            ]
            kept.asking.update(unasked)
            reads.update(removed.read_account(account, unasked, **asked, ask=True))
    return reads


def _kept_warnings(
    kept: removed_kept.SyncedReads | None, reads: dict[str, removed.Listing]
) -> list[dict[str, str]]:
    """What the held reads say, over the synced playlists this run answered (R-1716)."""
    if kept is None:
        return []
    return kept.warnings(account for account in reads if account != removed.HEARTS)


def retirable(reads: dict[str, removed.Listing]) -> list[removed.Listing]:
    """Each synced playlist the account no longer lists whose id answered not found on this read.

    THIS READ'S ANSWER, NEVER THE RECORD'S ALONE, and never one already retired.
    """
    return [
        one
        for one in reads.values()
        if one.not_found and one.noted is not None and not one.noted.is_retired
    ]


def retire(ctx, cfg) -> Envelope:
    """``--retire``: retire behind the explicit gate each playlist :func:`retirable` names (U320).

    Records nothing in the not found record until the gate answers
    ``retire``, then every read and each named playlist as retired by a
    person. The held reads (R-1716) are written as it reads, abort or not.
    It writes Cratekit's records only.
    """
    records, _unreadable = session.scan_log(cfg)
    found = removed.downloaded(cfg, records)
    reads, kept = _read_synced(cfg, found, every=True, record_now=False)
    named = retirable(reads)
    items = [
        {
            "action": "retire",
            "account": one.account,
            "name": one.name,
            "first seen unavailable": unavailable.day(one.noted.first),
            "seen unavailable": one.noted.seen(),
        }
        for one in named
        if one.noted is not None
    ]
    data = {
        # THE PLAYLISTS NAMED, NOT THE DATES, so drives either side of midnight
        # bind to one plan.
        "digest": digest_of(
            {
                "kind": "sync-removed-retire",
                "playlists": [{key: item[key] for key in ("account", "name")} for item in items],
            }
        ),
        "items": items,
        "totals": {"count": len(items), "playlists read": len(reads)},
        "chunk": None,
    }
    # A PLAYLIST THIS READ COULD NOT ASK IS SAID, so an outage is not a clean list.
    unasked = [
        one
        for one in reads.values()
        if (one.state in removed.NOT_WHOLE or one.state == removed.GONE) and not one.not_found
    ]
    warnings = _kept_warnings(kept, reads) + (
        [
            {
                "code": PARTIAL,
                "message": (
                    f"{len(unasked)} synced playlist(s) could not be read whole, or whose id "
                    f"failed other than not found, are not offered for retirement: "
                    + "; ".join(f"{one.name or one.account} ({one.why})" for one in unasked)
                ),
            }
        ]
        if unasked
        else []
    )
    if not named:
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=warnings)
    context = {
        "retire": [
            f"{item['account']}" + (f" ({item['name']})" if item["name"] else "")
            + f": the account no longer lists it and its id answered not found on "
            f"{item['seen unavailable']}"
            for item in items
        ],
        "writes": (
            "Cratekit's own record of these playlists as retired, so they hold no track "
            "and stop no offer of crate sync removed; nothing on the account, nothing in "
            "the database and no file. A playlist retired that opens again is read again"
        ),
    }
    if ctx.gate.require(_gate(ctx.entry, RETIRE_GATE), plan=data, context=context) != "retire":
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=warnings)
    moment = unavailable.now()
    unavailable.UnavailableRecord(cfg).update(
        {
            **removed.noted(reads),
            **{
                one.account: unavailable.retired_by_person(one.noted, moment)
                for one in named
                if one.noted is not None
            },
        }
    )
    return ctx.envelope(
        data=data,
        warnings=[
            *warnings,
            {
                "code": RETIRED_NOW,
                "message": (
                    f"{len(named)} synced playlist(s) retired: "
                    + ", ".join(item["account"] for item in items)
                    + ". Run crate sync removed again to plan without them"
                ),
            }
        ],
    )


# The rehearsal rule (U1178)


def classified(rows: Mapping[str, Mapping[str, Any]]) -> rehearsal_rule.Classified:
    """Every offered row is a change: it takes out of the collection what is there."""
    changed = tuple(
        f"takes {one.get('artist')} - {one.get('title')} ({key}) out of the collection"
        for key, one in rows.items()
    )
    return rehearsal_rule.Classified(adds=0, changes=len(changed), changed=changed)


def classify(plan: removed.RemovedPlan) -> rehearsal_rule.Classified:
    """The plan's offered rows, classified: each one a change."""
    return classified(frozen(plan)[FROZEN_ROWS])


def _verb(ctx) -> rehearsal_verbs.Verb:
    """The verb as this run's refusal names it: the command that rehearses this run's plan."""
    words = ["crate", "--run", ctx.run.run_id, *VERB_PATH, "--rehearse"]
    return dataclasses.replace(VERB, rehearse=shlex.join(words))


def judged(
    ctx, cfg: config.Config, plan: removed.RemovedPlan
) -> tuple[rehearsal_rule.Requirement, dict[str, Any]]:
    """Whether this plan must be rehearsed, and its verdict on the newest rehearsal of it."""
    needed = rehearsal_verbs.requirement(_verb(ctx), classify(plan), cfg)
    return needed, rehearsal_verbs.verdict(_verb(ctx), plan.digest, needed)


def frozen(plan: removed.RemovedPlan) -> dict[str, Any]:
    """What the gate's plan freezes on its run: its digest and every offered row (U1111)."""
    return {
        FROZEN_DIGEST: plan.digest,
        FROZEN_ROWS: {
            one.content_id: {
                "artist": one.artist,
                "title": one.title,
                "file": one.file,
                "removed_from": list(one.removed_from),
            }
            for one in plan.offered
        },
    }


def _thawed(ctx) -> tuple[str, dict[str, dict[str, Any]]] | None:
    """The plan this run's gate showed, or None when it showed none.

    REFUSED when what the run froze is not the plan its gate offers, or not a
    plan at all: a rehearsal of other rows is no rehearsal of the one offered.
    """
    held = ctx.run.frozen.get(CONFIRM_GATE)
    offered = ctx.run.offers.get(CONFIRM_GATE)
    if held is None and offered is None:
        return None
    rows = held.get(FROZEN_ROWS) if isinstance(held, Mapping) else None
    digest = held.get(FROZEN_DIGEST) if isinstance(held, Mapping) else None
    if (
        not isinstance(rows, Mapping)
        or not rows
        or not all(isinstance(one, Mapping) for one in rows.values())
        or not digest
        or digest != offered
    ):
        raise refuse(
            "decision-stale",
            f"run {ctx.run.run_id} holds no plan that is the one its gate {CONFIRM_GATE} "
            f"offers, so nothing was rehearsed; run `crate sync removed` again and rehearse "
            f"the run its gate shows",
            origin=_ORIGIN,
            detail={"run_id": ctx.run.run_id, "offered": offered, "frozen": digest},
        )
    return str(digest), {str(key): dict(value) for key, value in rows.items()}


def rehearse_removed(ctx, cfg: config.Config) -> Envelope:
    """``--rehearse``: the rows this run's gate showed taken out of a copy, and recorded.

    NO ACCOUNT CALL AND NO LIVE RECORD: nothing is read from the account and
    neither the not found record, the held reads nor the kept releases are
    written, since the rows are the ones the run froze when its gate showed
    them. The live database's content, the live library state folder and each
    offered row's music folder are witnessed before and after.
    """
    # BEFORE ANYTHING IS COPIED (R-733), as the apply asks it.
    session.assert_backup_acknowledged(cfg)
    thawed = _thawed(ctx)
    if thawed is None:
        message = (
            f"run {ctx.run.run_id} showed no removal at its gate {CONFIRM_GATE}, so there "
            f"is nothing to rehearse; run `crate sync removed`, and when its gate offers "
            f"a removal, rehearse it with crate --run <its run> sync removed --rehearse"
        )
        return ctx.envelope(
            data={
                "digest": "", "items": [], "totals": {"rehearsal": {"verdict": "none"}},
                "chunk": None,
            },
            outcome=Outcome.NO_OP,
            warnings=({"code": NOTHING_REHEARSED, "message": message},),
        )
    digest, rows = thawed
    verb = _verb(ctx)
    needed = rehearsal_verbs.requirement(verb, classified(rows), cfg)
    declared = active_taxonomy.load(cfg)

    def write(area_cfg: config.Config, db: Any) -> dict[str, Any]:
        done = removed.commit_removal(
            area_cfg,
            db,
            list(rows),
            about=rows,
            workflow=removed.WORKFLOW,
            intake_tree=declared.intake.id,
            registry=tree_registry.read(area_cfg),
            analysis_roots=analysis_store.watch_roots(area_cfg),
        )
        return {
            "removed": len(rows),
            "rows deleted": sum(done.deleted.values()),
            "memberships renumbered": done.renumbered,
        }

    folders = sorted({str(Path(one["file"]).parent) for one in rows.values() if one.get("file")})
    facts_kept = rehearsal_verbs.rehearse(
        cfg, ctx.run.run_id, verb, digest=digest,
        plan=sorted(rows), needed=needed, write=write,
        folders=[Path(one) for one in folders], witness_state=True,
    )
    items = [{"action": removed.OFFERED, "content_id": key, **one} for key, one in rows.items()]
    return ctx.envelope(
        data={
            "digest": digest, "items": items, "totals": {"rehearsal": facts_kept}, "chunk": None,
        },
        warnings=(
            {
                "code": REHEARSED,
                "message": (
                    f"the removal was rehearsed on a copy: {facts_kept['removed']} track(s) "
                    f"taken out of the copy's collection, {facts_kept['rows deleted']} row(s) "
                    f"in all, read back and checked; nothing in the library, on the account "
                    f"or in Cratekit's records of them was written, so answer the gate "
                    f"{CONFIRM_GATE} of run {ctx.run.run_id} to write it"
                ),
            },
        ),
    )


def sync_removed(ctx) -> Envelope:
    """Answer each removed track, then, behind the gate, take the offered rows out of the collection."""
    cfg = sync_cli._load()
    if getattr(ctx.args, "rehearse", False):
        return rehearse_removed(ctx, cfg)
    if getattr(ctx.args, "retire", False):
        return retire(ctx, cfg)
    declared = active_taxonomy.load(cfg)
    registry = tree_registry.read(cfg)
    records, unreadable = session.scan_log(cfg)
    found = removed.downloaded(cfg, records)
    # R-2653. BEFORE THE ACCOUNT IS ASKED, so an unreadable record refuses at
    # no call and offers nothing; read once, so the apply's replan reads it too.
    record = removed_withdrawn.WithdrawnRecord(cfg)
    recorded = record.read()
    offers = _offers(cfg)
    with rb_writer.read_only_copy(rb_writer.live_db_path(cfg), cfg=cfg) as db:

        def planned(reads):
            before = removed.held_withdrawn(recorded, reads)
            return dict(reads), before, removed.plan_removed(
                cfg,
                db,
                records=records,
                found=found,
                reads=reads,
                offers=offers,
                unreadable=len(unreadable),
                before=before,
            )

        first: list[Any] = []

        def offers_a_row(reads) -> bool:
            first[:] = planned(reads)
            return bool(first[-1].offered)

        reads, kept = _read_synced(cfg, found, every=False, offers_a_row=offers_a_row)
        # TAKEN AGAIN ONLY WHERE ASKING CHANGED WHAT A PLAYLIST HOLDS (R-3008).
        _over, before, plan = first if first and first[0] == reads else planned(reads)
    _record_withdrawn(record, recorded, before, plan)
    data = payload(plan)
    warnings = warnings_of(plan, offers) + _kept_warnings(kept, reads)
    if not plan.offered:
        return ctx.envelope(
            data=data,
            outcome=Outcome.OK if plan.answers else Outcome.NO_OP,
            warnings=warnings,
        )
    # BEFORE THE GATE (R-733), and only once something is offered.
    session.assert_backup_acknowledged(cfg)
    synced = tuple(account for account in reads if account != removed.HEARTS)
    spec = _gate(ctx.entry)
    # U1178. THE PLAN THE GATE SHOWS, frozen on its run, so a rehearsal under
    # it asks the account nothing; the verdict is shown beside it.
    ctx.run.frozen[CONFIRM_GATE] = frozen(plan)
    needed, ruled = judged(ctx, cfg, plan)
    shown = {**facts(plan, kept, synced), **rehearsal_verbs.facts(needed, ruled)}
    if ctx.gate.require(spec, plan=data, context=shown) != "apply":
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=warnings)
    # ANY ANSWER ONLY OVER ONE THE RULE REQUIRES (U1178), before the database is opened to write.
    rehearsal_verbs.assert_may_apply(
        _verb(ctx), spec.name, ruled, needed, actor=approving_actor(ctx, spec)
    )
    done = written(
        cfg,
        plan,
        declared=declared,
        registry=registry,
        records=records,
        found=found,
        reads=reads,
        offers=offers,
        unreadable=len(unreadable),
        before=before,
    )
    # PROVEN ONLY BY A REMOVAL THAT READ BACK, which ``written`` refuses otherwise.
    rehearsal_verbs.prove(_verb(ctx), ctx.run.run_id, ruled, needed)
    data["totals"] = {
        **data["totals"],
        "removed": len(done.rows),
        "rows deleted": sum(done.deleted.values()),
    }
    return ctx.envelope(
        data=data,
        warnings=[
            *warnings,
            {
                "code": APPLIED,
                "message": (
                    f"{len(done.rows)} track(s) taken out of the rekordbox collection, "
                    f"{sum(done.deleted.values())} row(s) in all and {done.renumbered} "
                    f"playlist membership(s) after them renumbered, each read back from the "
                    f"database: "
                    + "; ".join(f"{one.artist} - {one.title}" for one in done.rows)
                    + f". No file was touched: crate delete review offers each file to "
                    f"the Trash. Undo with a restore of session {done.session_id}"
                ),
            },
        ],
    )


def _record_withdrawn(
    record: removed_withdrawn.WithdrawnRecord,
    recorded: dict[str, removed_withdrawn.Kept],
    before: dict[str, removed_withdrawn.Kept],
    plan: removed.RemovedPlan,
) -> None:
    """Record what this plan kept on the catalogue's answer, and let go what is listed again (R-2653).

    WRITTEN BEFORE THE GATE, so a run aborted or left waiting still keeps
    them; the drive that answers the gate reads them back under the same
    reasons, so its digest is the one answered.
    """
    moment = unavailable.stamp(unavailable.now())
    changes: dict[str, removed_withdrawn.Kept | None] = {
        release: None for release in recorded if release not in before
    }
    changes.update(
        {one.release: dataclasses.replace(one, first=moment) for one in plan.withdrawn}
    )
    if changes:
        record.update(changes)


def _offers(cfg) -> removed.Offers:
    """The catalogue's offers, the account opened only at the first question (R-2650, U1112)."""

    def opened() -> Any:
        from cratekit.modules.outbound import account as outbound_account

        return outbound_account.resolve(cfg)

    return removed.Offers(opened)


def written(
    cfg,
    plan: removed.RemovedPlan,
    **kwargs: Any,
) -> removed.Removed:
    """Apply the plan through a handle of this function's own, opened to write."""
    db = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
    try:
        return removed.apply_removed(
            cfg, db, plan, analysis_roots=analysis_store.watch_roots(cfg), **kwargs
        )
    finally:
        rb_writer.close_db(db)


__all__ = [
    "APPLIED", "CONFIRM_GATE", "GONE", "NOTHING_REHEARSED", "REHEARSED", "VERB", "HEARTS_WITHHELD", "PARTIAL", "RECORDS_UNREADABLE",
    "RELINKED", "RETIRED", "RETIRED_NOW", "RETIRE_COMMAND", "RETIRE_GATE", "UNAVAILABLE", "WITHDRAWN", "build_removed",
    "classified", "classify", "facts", "frozen", "judged", "payload", "rehearse_removed", "retirable", "retire", "sync_removed", "written"
]
