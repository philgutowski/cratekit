"""Whether a gated database write is rehearsed on a disposable copy first (U1092).

Decided by Phillip on 2026-12-09, replacing the rule that rehearsed every
write: a plan is rehearsed when it can touch what the library already holds,
or is large, or its verb or its write code is unproven. A plan that only adds
goes straight to its gate. The classification is the verb's, computed from
its plan's own items into a :class:`Classified`; the rule is here, once, so
every verb on it answers alike, and a verb not on it keeps rehearsing every
write. The guarded writer's adds only mark (:func:`cratekit.core.rb_writer.adds_only`)
is the backstop: a plan classified adds only whose commit would change a row
that existed before the run is refused there and rolled back.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import re
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import cratekit
from cratekit.core import config

#: The verdict a gate screen and a pass's summary carry when no rehearsal was
#: required and none was kept, so the plan went straight to its gate.
VERDICT_SKIPPED = "skipped"

#: The words a gate screen says a plan that went straight to its gate under.
SKIPPED_WORDS = "adds only, not rehearsed"


@dataclasses.dataclass(frozen=True, slots=True)
class Classified:
    """A plan's items split into what only adds and what changes what is there.

    An add is a new row, a new file placed where none was, a new playlist or
    folder, a new membership, or a field set on a row this same run created. A
    change is anything that removes, moves, renames, replaces, trashes or
    rewrites what existed before the run. ``changed`` names each change in
    words, as many as there are.
    """

    adds: int
    changes: int
    changed: tuple[str, ...] = ()

    @property
    def items(self) -> int:
        return self.adds + self.changes

    @property
    def adds_only(self) -> bool:
        return self.changes == 0

    def counts(self) -> dict[str, int]:
        """The two counts a gate screen shows."""
        return {"adds": self.adds, "changes": self.changes}


@dataclasses.dataclass(frozen=True, slots=True)
class Requirement:
    """Whether a plan must be rehearsed, every reason it must, and what it was judged on."""

    verb: str
    classified: Classified
    #: The fingerprint of the verb's write modules now.
    fingerprint: str
    #: Every reason a rehearsal is required; empty when it is skipped.
    reasons: tuple[str, ...]

    @property
    def required(self) -> bool:
        return bool(self.reasons)

    def sentence(self) -> str:
        """The requirement in one sentence, as a gate screen and a refusal say it."""
        counted = f"{self.classified.adds} add(s), {self.classified.changes} change(s)"
        if not self.required:
            return f"{SKIPPED_WORDS}: {counted}"
        return f"a rehearsal is required ({counted}): " + "; ".join(self.reasons)

    def facts(self) -> dict[str, Any]:
        """The requirement as a gate screen and a run record keep it."""
        return {
            "required": self.required,
            "reasons": list(self.reasons),
            **self.classified.counts(),
            "changed": list(self.classified.changed[:CHANGED_SHOWN]),
            "fingerprint": self.fingerprint,
        }


#: At most this many changes are named on a screen; the count says the rest.
CHANGED_SHOWN = 20


def fingerprint(sources: Sequence[str]) -> str:
    """The sha256 of every named source of the package, in the order named.

    ``sources`` are paths relative to the ``cratekit`` package, a folder
    standing for every ``.py`` file under it, in sorted order, each read as a
    file so naming a toggleable module imports nothing. A source that cannot
    be read is hashed as its name and the word absent, so a missing one
    changes the fingerprint rather than passing.
    """
    root = Path(cratekit.__file__).resolve().parent
    digest = hashlib.sha256()
    for name in sources:
        found = root / name
        files = sorted(found.rglob("*.py")) if found.is_dir() else [found]
        for one in files:
            digest.update(one.relative_to(root).as_posix().encode() + b"\0")
            try:
                digest.update(one.read_bytes())
            except OSError:
                digest.update(b"absent")
            digest.update(b"\0")
    return digest.hexdigest()


def threshold(cfg: config.Config) -> int:
    """``gates.rehearsal_threshold``: the most items a plan may hold and skip its rehearsal."""
    return int(cfg.gates.rehearsal_threshold)


def rehearsal_required(
    classified: Classified,
    verb: str,
    *,
    cfg: config.Config,
    sources: Sequence[str],
    small_adds: bool = False,
) -> Requirement:
    """Whether ``verb``'s plan, classified, must be rehearsed before its apply.

    REQUIRED when any of these holds, every one that holds named: the plan
    holds a change; it holds more items than ``gates.rehearsal_threshold``;
    the verb has no recorded live apply that followed an equal rehearsal; or
    the code that writes for the verb has changed since that rehearsal.
    Skipped otherwise.

    ``small_adds`` is the one exemption (U1142, decided by Phillip on
    2026-12-17, "you don't have to run a rehearsal for small changes like
    these"): for a verb that sets it, a plan that only adds and holds no more
    items than the threshold is skipped although the verb is unproven or its
    write code changed. It moves nothing else: a change or a plan over the
    threshold still names both proof reasons beside its own. Only
    ``playlist add`` sets it (:attr:`rehearsal_verbs.Verb.small_adds_unrehearsed`).
    """
    now = fingerprint(sources)
    reasons: list[str] = []
    if classified.changes:
        reasons.append(
            f"the plan holds {classified.changes} change(s) to what the library already holds"
        )
    most = threshold(cfg)
    if classified.items > most:
        reasons.append(
            f"the plan holds {classified.items} items, more than gates.rehearsal_threshold, {most}"
        )
    # THE EXEMPTION READS ONLY A PLAN WITH NO OTHER REASON: adds only, at or under the threshold.
    if small_adds and not reasons:
        return Requirement(verb=verb, classified=classified, fingerprint=now, reasons=())
    proven = last_proven(verb)
    if proven is None:
        reasons.append(f"{verb} has no recorded live apply that followed an equal rehearsal")
    elif proven.get("fingerprint") != now:
        reasons.append(
            f"the code that writes for {verb} has changed since its last equal rehearsal, "
            f"under run {proven.get('rehearsal_run') or 'unnamed'}"
        )
    return Requirement(verb=verb, classified=classified, fingerprint=now, reasons=tuple(reasons))


# The record of a live apply that followed an equal rehearsal


def _proven_dir() -> Path:
    return config.state_path("rehearsals") / PROVEN_DIRNAME


#: The folder under the rehearsal records that holds one record per verb proven.
PROVEN_DIRNAME = "proven"


def _slug(verb: str) -> str:
    return re.sub(r"[^A-Za-z0-9-]+", "-", verb).strip("-") or "verb"


def last_proven(verb: str) -> dict[str, Any] | None:
    """The newest live apply of ``verb`` that followed an equal rehearsal, or None.

    A record that cannot be read, or names another verb, is none: absence of a
    readable proof is never a proof.
    """
    path = _proven_dir() / f"{_slug(verb)}.json"
    try:
        body = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(body, dict) or body.get("verb") != verb or not body.get("fingerprint"):
        return None
    return body


def record_proven(verb: str, *, run_id: str, rehearsal_run: str, fingerprint: str) -> Path:
    """Record that ``verb``'s live apply under ``run_id`` followed an equal rehearsal."""
    folder = _proven_dir()
    config.mkdir_mounted(folder)
    path = folder / f"{_slug(verb)}.json"
    body = {
        "verb": verb,
        "run_id": run_id,
        "rehearsal_run": rehearsal_run,
        "fingerprint": fingerprint,
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(body, sort_keys=True, indent=1))
    os.replace(temporary, path)
    return path
