"""Which volume a library's state belongs to, and whether it is an unfinished fork (U975).

Two library state entries. The volume record names the volume this library's state
was made for, so state found on a volume of another identity is read as what it is,
a copy made without the fork verb. The fork record says a library is a fork, in
progress until the fork writes it finished, last.

Both are read before any write: by the session gates, which every destructive
operation passes (KTD24), and by setup. A library with no volume record, which is
every library before this unit, gains one at its next gated session against the
identity its configuration records. This layer names no verb (D2): the remedy is
a token the command line renders.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any, Mapping

from cratekit.core import config, preflight
from cratekit.core.cause import Scope, refuse
from cratekit.core.exit_codes import Remedy

#: The two inventory keys, spelled once.
VOLUME_RECORD_KEY = "volume_record"
FORK_RECORD_KEY = "fork_record"

#: The shape both records carry, so a later shape is told from a damaged one.
RECORD_FORMAT = 1


class ForkState(StrEnum):
    """Where a fork got to. Only ``FINISHED`` is a library anyone may use."""

    IN_PROGRESS = "in-progress"
    FINISHED = "finished"


def _now(now: datetime | None) -> str:
    return (now or datetime.now(timezone.utc)).isoformat()


def _unusable(path: Path, why: str) -> Exception:
    return refuse(
        "library-identity-record-unusable",
        f"{path} could not be read as this library's identity record ({why}), so "
        f"whether this state belongs to the volume it is on is unknown; nothing is "
        f"written over state whose owner cannot be read",
        remedy=Remedy.REPORT_DEFECT,
        scope=Scope.RUN,
        detail={"path": str(path), "why": why},
    )


def _read(path: Path) -> Mapping[str, Any] | None:
    """One record as a mapping, None when absent; a record that is there and
    cannot be read refuses rather than reading as absent."""
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise _unusable(path, f"it could not be opened: {exc}") from exc
    try:
        document = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise _unusable(path, "it is not JSON") from exc
    if not isinstance(document, dict) or document.get("format") != RECORD_FORMAT:
        raise _unusable(path, f"it is not a format {RECORD_FORMAT} record")
    return document


def _write(path: Path, document: Mapping[str, Any]) -> Path:
    payload = (json.dumps(dict(document), indent=2, sort_keys=True) + "\n").encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    config.atomic_write_bytes(payload, path)
    return path


def volume_record_path(cfg: config.Config) -> Path:
    return config.state_path(VOLUME_RECORD_KEY, cfg)


def fork_record_path(cfg: config.Config) -> Path:
    return config.state_path(FORK_RECORD_KEY, cfg)


def recorded_volume(cfg: config.Config) -> str | None:
    """The identity this library's state records it belongs to, or None when it
    records none."""
    document = _read(volume_record_path(cfg))
    if document is None:
        return None
    identity = document.get("identity")
    if not isinstance(identity, str) or not identity.strip():
        raise _unusable(volume_record_path(cfg), "it names no identity")
    return identity


def record_volume(cfg: config.Config, identity: str, *, now: datetime | None = None) -> Path:
    """Record ``identity`` as the volume this library's state belongs to."""
    return _write(
        volume_record_path(cfg),
        {"format": RECORD_FORMAT, "identity": identity, "recorded": _now(now)},
    )


def fork_record(cfg: config.Config) -> Mapping[str, Any] | None:
    """The fork record, or None for a library that is not a fork."""
    document = _read(fork_record_path(cfg))
    if document is None:
        return None
    try:
        ForkState(document.get("state"))
    except ValueError as exc:
        raise _unusable(fork_record_path(cfg), "it names no fork state") from exc
    return document


def fork_state(cfg: config.Config) -> ForkState | None:
    """Where this library's fork got to, or None when it is not a fork."""
    document = fork_record(cfg)
    return None if document is None else ForkState(document["state"])


def record_fork_started(
    cfg: config.Config, source: str, *, now: datetime | None = None,
    drive: Mapping[str, Any] | None = None,
) -> Path:
    """The first thing a fork writes: in progress, from the source volume ``source``,
    so a rerun resumes only its own fork. ``drive`` is what the fork's drive was
    named (U981), which a rerun reads rather than asking again."""
    document: dict[str, Any] = {
        "format": RECORD_FORMAT,
        "state": str(ForkState.IN_PROGRESS),
        "source": preflight.normalize_identity(source),
        "started": _now(now),
    }
    if drive is not None:
        document["drive"] = dict(drive)
    return _write(fork_record_path(cfg), document)


def record_fork_finished(
    cfg: config.Config, *, now: datetime | None = None, drive: Mapping[str, Any] | None = None
) -> Path:
    """The last thing a fork writes. It names no source: the finished library
    carries nothing of the first library but what travelled. ``drive`` is kept,
    since it names only the fork's own drive."""
    document: dict[str, Any] = {
        "format": RECORD_FORMAT, "state": str(ForkState.FINISHED), "finished": _now(now),
    }
    if drive is not None:
        document["drive"] = dict(drive)
    return _write(fork_record_path(cfg), document)


def _at_root(root: Path | str, state_dirname: str, key: str) -> Path:
    """Where ``key`` sits under a library root, before a configuration names it.
    The same derivation as ``config.state_path``; ``tests/test_fork.py`` holds
    the two together."""
    entry = config.state_file(key)
    subdir = config._LIBRARY_SUBDIR_BY_ROLE[entry.snapshot]
    return Path(root) / state_dirname / subdir / entry.relative


def finished_fork_identity(root: Path | str, state_dirname: str) -> str | None:
    """The volume a finished fork at ``root`` records it was made on, or None
    when the library there is not a finished fork. Read by setup, whose
    configuration may still name the drive the fork was made from."""
    fork = _read(_at_root(root, state_dirname, FORK_RECORD_KEY))
    if fork is None or fork.get("state") != ForkState.FINISHED:
        return None
    volume = _read(_at_root(root, state_dirname, VOLUME_RECORD_KEY))
    identity = None if volume is None else volume.get("identity")
    return identity if isinstance(identity, str) and identity.strip() else None


def assert_library_belongs_here(cfg: config.Config, identity: str | None) -> str | None:
    """Refuse library state that is an unfinished fork, or that a volume record
    says belongs to a volume other than ``identity``. Reads only.

    Returns the recorded identity, or None when none is recorded. With no
    ``identity`` to compare (a platform that reports none) only the fork check
    runs, since nothing can be proved either way.
    """
    if fork_state(cfg) is ForkState.IN_PROGRESS:
        raise refuse(
            "library-fork-unfinished",
            f"the library at {cfg.library.root} is a fork that never finished, so "
            f"some of its music, its database or its state may be missing; it is "
            f"not used until the fork that made it is run again to the end",
            remedy=Remedy.FORK_LIBRARY,
            scope=Scope.RUN,
            detail={
                "configured_root": str(cfg.library.root),
                "fork_record": str(fork_record_path(cfg)),
            },
        )
    recorded = recorded_volume(cfg)
    if recorded is None or identity is None:
        return recorded
    if preflight.same_identity(recorded, identity):
        return recorded
    raise refuse(
        "library-copied-without-fork",
        f"the library state at {cfg.library.root} belongs to volume {recorded}, "
        f"and it is on volume {identity}. That is a copy of another library made "
        f"without the fork, which would act on that library's account, pairs and "
        f"backups as if they were this one's; a second person's own library is made "
        f"with the fork, from the first library's drive",
        remedy=Remedy.FORK_LIBRARY,
        scope=Scope.RUN,
        detail={
            "configured_root": str(cfg.library.root),
            "recorded_identity": recorded,
            "observed_identity": identity,
            "volume_record": str(volume_record_path(cfg)),
        },
    )


def record_volume_if_absent(
    cfg: config.Config, identity: str | None, *, now: datetime | None = None
) -> bool:
    """Give a library with no volume record one, against ``identity``. True when
    written. Called after :func:`assert_library_belongs_here` passed."""
    if identity is None or recorded_volume(cfg) is not None:
        return False
    record_volume(cfg, identity, now=now)
    return True


__all__ = [
    "FORK_RECORD_KEY",
    "RECORD_FORMAT",
    "VOLUME_RECORD_KEY",
    "ForkState",
    "assert_library_belongs_here",
    "fork_record",
    "fork_record_path",
    "finished_fork_identity",
    "fork_state",
    "record_fork_finished",
    "record_fork_started",
    "record_volume",
    "record_volume_if_absent",
    "recorded_volume",
    "volume_record_path",
]
