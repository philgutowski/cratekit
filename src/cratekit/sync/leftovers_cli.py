"""``sync.leftovers``: the tracks marked sync playlists were settled without, by playlist (U1088).

A READ. It opens no database, asks no gate and writes nothing: it reads the
leftovers log (:mod:`cratekit.sync.leftovers`), and the review queue for the
answer each question has had since. One answered keep is not listed, and leaves
the log at the next mark that takes a playlist and finds that version in the
library; one answered for the other version stays listed and says so, since a
marked playlist is never swept again, so no pass downloads it. A log that cannot be read refuses, never read
as empty.

Layer: modules. The builder's parameters are unannotated so this file does not
import the CLI registry (KTD23).
"""

from __future__ import annotations

import dataclasses
from typing import Any

from cratekit.cli.output import Envelope
from cratekit.core import config, review
from cratekit.core.cause import Outcome
from cratekit.sync import cli as sync_cli
from cratekit.sync import leftovers


def build_leftovers(parser, entry) -> None:
    del entry
    # No arguments: the log is listed whole; ``--output json`` is the global flag.
    parser.set_defaults(_handler=sync_leftovers)


#: What the listing adds to a question answered for the other version since.
OTHER_SAID = (
    "was answered for the other version, which no pass downloads, since a marked "
    "playlist is never swept again"
)


def _answers(cfg: config.Config, entries: list[leftovers.Leftover]) -> dict[str, review.Verdict]:
    """The person's answer each question among ``entries`` has had since, by item."""
    asked = [one.item_id for one in entries if one.kind == leftovers.ASKED]
    if not asked or not review.queue_path(cfg).exists():
        return {}
    with review.open_store(cfg) as store:
        found = [review.find(store, item_id) for item_id in asked]
    return {
        item.item_id: item.verdict
        for item in found
        if item is not None and item.verdict in review.PERSON_VERDICTS
    }


def _check(playlist: dict[str, Any]) -> dict[str, Any]:
    kinds = ", ".join(f"{kind} {playlist[kind]}" for kind in leftovers.KINDS)
    tracks = "; ".join(f"{row['track']} ({row['reason']}: {row['why']})" for row in playlist["tracks"])
    return {
        "key": f"sync.leftovers.{playlist['id']}",
        "title": playlist["name"] or playlist["id"],
        "status": "info",
        "detail": f"{playlist['count']} track(s) left behind ({kinds}): {tracks}",
        "remedy": None,
    }


def sync_leftovers(ctx) -> Envelope:
    cfg = sync_cli._load()
    log = leftovers.LeftoversLog(cfg)
    entries = list(log.read().values())
    answers = _answers(cfg, entries)
    kept = {item for item, verdict in answers.items() if verdict is review.Verdict.ACCEPTED}
    listed = [
        one
        if answers.get(one.item_id) is not review.Verdict.REJECTED
        else dataclasses.replace(one, why=f"review item {one.item_id} {OTHER_SAID}")
        for one in entries
        if not (one.item_id and one.item_id in kept)
    ]
    playlists = leftovers.grouped(listed)
    totals = {kind: sum(1 for one in listed if one.kind == kind) for kind in leftovers.KINDS}
    checks = [_check(playlist) for playlist in playlists]
    checks.append(
        {
            "key": "sync.leftovers.counts",
            "title": "every track left behind",
            "status": "info",
            "detail": (
                f"{len(listed)} track(s) in {len(playlists)} playlist(s), "
                + ", ".join(f"{kind} {count}" for kind, count in totals.items())
                + (
                    f"; {len(kept)} more answered keep since, each leaving the log at the "
                    f"next mark that takes a playlist and finds that version in the library"
                    if kept
                    else ""
                )
                + f"; the log is {log.path}"
            ),
            "remedy": None,
        }
    )
    summary = {
        "log": str(log.path),
        "count": len(listed),
        **totals,
        "answered_keep": len(kept),
        "playlists": playlists,
    }
    return ctx.envelope(data={"checks": checks, "summary": summary}, outcome=Outcome.OK)


__all__ = ["build_leftovers", "sync_leftovers"]
