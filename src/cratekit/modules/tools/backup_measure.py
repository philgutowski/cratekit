"""Where a backup portion's time went and why each file was sent (U1127).

Read off rclone's own JSON log, never derived from a plan: the seconds rclone
spent transferring, against the rest of the portion (the walk, the listing,
the comparison and the record), and each file sent as ``new``, ``changed`` or
``renamed``. rclone logs one line a file at INFO, which :data:`SENT_LOG_ARGS`
asks for on the files portion's sending commands:

* ``Copied (new)`` for every upload, a changed file included, since with a
  backup directory the old copy is moved aside first, logged ``Moved
  (server-side)`` under the same name with no destination;
* ``Renamed from "old"`` for a file moved server side under
  ``--track-renames``, its hash matching, with nothing uploaded.

So ``changed`` is a copied name the same log moved aside, or one rclone says it
replaced, or one the caller's record already held; any other copy is ``new``.
Bytes are the caller's own sizes of those names, because rclone's ``bytes``
total also counts what it moved server side (measured on rclone 1.60.1, where
a 5 KB file replaced read as 10 KB sent). A count that could not be read is
None, never zero.
"""

from __future__ import annotations

import json
from collections.abc import Collection, Mapping, Sequence

#: What makes rclone log each file it copies, moves or renames.
SENT_LOG_ARGS: tuple[str, ...] = ("--log-level", "INFO")
#: What makes a full mirror move a renamed file server side instead of sending
#: it again, ONLY WHEN ITS HASH MATCHES: the strategy is spelled, never left to
#: rclone's default, so a file whose content differs is always an upload.
TRACK_RENAMES_ARGS: tuple[str, ...] = ("--track-renames", "--track-renames-strategy", "hash")

NEW = "new"
CHANGED = "changed"
RENAMED = "renamed"
REASONS: tuple[str, ...] = (NEW, CHANGED, RENAMED)

#: The fact summary's keys for the measures a completed portion keeps, spelled
#: once on this side and once in ``core.backup_facts``, which reads them back
#: for doctor; a test holds the two spellings to each other.
LISTING_SECONDS = "listing_seconds"
SENDING_SECONDS = "sending_seconds"
UPLOADED_BYTES = "uploaded_bytes"
SENT_KEYS: Mapping[str, str] = {reason: f"sent_{reason}" for reason in REASONS}


def parsed(line: str) -> object:
    try:
        return json.loads(line)
    except ValueError:
        return None


def logged(stderr: str) -> list[dict]:
    """The JSON objects one command logged, skipping every line that is not one."""
    return [entry for entry in map(parsed, stderr.splitlines()) if isinstance(entry, dict)]


def totals(stderr: str) -> Mapping[str, object] | None:
    """The last totals one command logged, or None when it logged none."""
    found: Mapping[str, object] | None = None
    for entry in logged(stderr):
        stats = entry.get("stats")
        if isinstance(stats, dict):
            found = stats
    return found


def sending_seconds(logs: Sequence[str]) -> float | None:
    """The seconds rclone spent transferring over ``logs``, one command's log
    each, or None when any gave no number."""
    spent = 0.0
    for stderr in logs:
        seconds = (totals(stderr) or {}).get("transferTime")
        # A bool is an ``int`` to ``isinstance`` and no number of seconds.
        if isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
            return None
        spent += seconds
    return round(spent, 1)


def sent_by_reason(
    logs: Sequence[str], *, sizes: Mapping[str, int] | None = None,
    known: Collection[str] | None = None,
) -> dict[str, dict[str, int | None]] | None:
    """Files sent over ``logs`` by why, each with its bytes, or None when a
    command logged no totals, so its log was not read as rclone's.

    ``sizes`` is the caller's size of each name, and a reason whose every name
    is not in it has None for bytes. ``known`` is the names the mirror was
    recorded as holding, which makes a copy of one ``changed`` whatever the
    log's wording.
    """
    names: dict[str, list[str]] = {reason: [] for reason in REASONS}
    for stderr in logs:
        if totals(stderr) is None:
            return None
        entries = logged(stderr)
        aside = {
            str(entry.get("object")) for entry in entries
            if str(entry.get("msg", "")).startswith("Moved") and " to: " not in str(entry["msg"])
        }
        for entry in entries:
            message, name = str(entry.get("msg", "")), entry.get("object")
            if not isinstance(name, str):
                continue
            if message.startswith("Renamed from"):
                names[RENAMED].append(name)
            elif "Copied (" in message:
                held = name in aside or "replaced existing" in message
                held = held or (known is not None and name in known)
                names[CHANGED if held else NEW].append(name)
    out: dict[str, dict[str, int | None]] = {}
    for reason, found in names.items():
        # Nothing sent is no bytes, whatever is known; else every name's size or None.
        held = sizes or {}
        sized = sum(held[name] for name in found) if all(n in held for n in found) else None
        out[reason] = {"files": len(found), "bytes": sized}
    return out


def measures(
    seconds: float | None, logs: Sequence[str], *, by_reason: bool,
    sizes: Mapping[str, int] | None = None, known: Collection[str] | None = None,
) -> dict[str, object]:
    """One portion's measures: ``sending_seconds`` rclone spent transferring,
    ``listing_seconds`` the rest of the portion, and ``sent`` by reason where
    its commands log each file (``by_reason``), else None."""
    sending = sending_seconds(logs)
    listing = None
    if seconds is not None and sending is not None:
        listing = round(max(0.0, seconds - sending), 1)
    sent = sent_by_reason(logs, sizes=sizes, known=known) if by_reason else None
    uploaded = None
    if sent is not None and all(sent[r]["bytes"] is not None for r in (NEW, CHANGED)):
        uploaded = sent[NEW]["bytes"] + sent[CHANGED]["bytes"]  # type: ignore[operator]
    return {
        LISTING_SECONDS: listing, SENDING_SECONDS: sending, "sent": sent,
        UPLOADED_BYTES: uploaded,
    }


def summary_fields(measured: Mapping[str, object] | None) -> dict[str, object]:
    """The measures a fact keeps, flat, each left out where it was not read."""
    if not measured:
        return {}
    out: dict[str, object] = {
        key: measured[key]
        for key in (LISTING_SECONDS, SENDING_SECONDS, UPLOADED_BYTES)
        if measured.get(key) is not None
    }
    sent = measured.get("sent")
    if isinstance(sent, Mapping):
        out.update({SENT_KEYS[reason]: sent[reason]["files"] for reason in REASONS})
    return out


__all__ = [
    "CHANGED", "LISTING_SECONDS", "NEW", "REASONS", "RENAMED", "SENDING_SECONDS", "SENT_KEYS",
    "SENT_LOG_ARGS", "TRACK_RENAMES_ARGS", "UPLOADED_BYTES", "logged", "measures", "parsed",
    "sending_seconds", "sent_by_reason", "summary_fields", "totals",
]
