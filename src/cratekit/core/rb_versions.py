"""A rekordbox update that leaves the database unchanged is accepted on its own (U978).

Part of :mod:`cratekit.core.rb_writer`'s chain, the step behind the application
pin. The pin refuses any installed version that is not EXACTLY the recorded
one, since key extraction has broken across a point release. This part lets a
new version through only when a PROBE ON A DISPOSABLE COPY shows the database
is the one already validated, by five checks in order:

1. ``key``: the copy opens and reads under the pinned binding;
2. ``db_version``: the stored ``DBVersion`` equals the schema pin;
3. ``integrity``: SQLite's ``integrity_check`` reads ok;
4. ``canary``: the canary tables read;
5. ``fingerprint``: the schema fingerprint equals the recorded baseline.

The probe never opens the live file (the solutions entry on a read only check
over a write-ahead-log database), and refuses while rekordbox or its agent
runs, before copying. A version is probed once: an accepted one is opened
again with no copy, its live fingerprint compared at the open.

THE RECORD IS INSTALLATION STATE, ``rekordbox_versions``, NEVER
``config.toml``: ``pinned_app_version`` stays the human's baseline. NO
BASELINE, NO ACCEPTANCE: until a fingerprint is recorded (by setup, by the
pinned version's first committed write, or by the accept verb), a
new version refuses as before. An unreadable record is no baseline, and no
automatic path writes over it.

Every seam a test patches is read through ``rb_writer`` at call time (U300).
LAYER: infrastructure. It carries remediation TOKENS, never user text (D2).
"""

from __future__ import annotations

import datetime
import hashlib
import json
import logging
import weakref
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from cratekit.core import config
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import Remedy
from cratekit.core.rb_call_time import writer as _writer

#: The writer's own logger, so a record reads as the chain's.
logger = logging.getLogger("cratekit.core.rb_writer")

#: The installation state entry the record lives in (``config.STATE_FILES``).
STATE_KEY = "rekordbox_versions"

#: The record's format, refused when another is found, so a later shape is never misread.
RECORD_FORMAT = 1

#: The five checks, in the order the probe runs them.
CHECKS = ("key", "db_version", "integrity", "canary", "fingerprint")

OK = "ok"
NOT_RUN = "not run"

#: The cause every failed probe raises, its failed check named in the detail.
PROBE_REFUSED = "app-version-probe-refused"

#: What a person does about each failed check. Only a changed fingerprint is a
#: pin move a person may make; a key or schema version change is a code change,
#: and a copy that fails to read is the database's own problem.
REMEDY_BY_CHECK: Mapping[str, Remedy] = {
    "key": Remedy.UPGRADE_CRATEKIT,
    "db_version": Remedy.UPGRADE_CRATEKIT,
    "integrity": Remedy.REVALIDATE_PINS,
    "canary": Remedy.REVALIDATE_PINS,
    "fingerprint": Remedy.ACCEPT_REKORDBOX_VERSION,
}

#: A table's columns: name, declared type, primary key position, not null.
Shape = dict[str, list[list[Any]]]


def _today() -> str:
    """Today's date, the one clock this part reads, so a test can name the day."""
    return datetime.date.today().isoformat()


# ---------------------------------------------------------------------------
# The schema fingerprint
# ---------------------------------------------------------------------------


def schema_shape(db: Any) -> Shape:
    """Every table and its columns, read through an OPEN handle, so an encrypted file is read.

    Tables sorted by name, SQLite's own ``sqlite_`` tables left out, each
    column as name, declared type (upper case), primary key position and not
    null, in column order. Row content is never read. IT DOES NOT CATCH.
    """
    from sqlalchemy import text

    rows = db.session.execute(
        text("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite!_%' ESCAPE '!'")
    )
    shape: Shape = {}
    for name in sorted(str(row[0]) for row in rows):
        quoted = name.replace('"', '""')
        columns = db.session.execute(text(f'PRAGMA table_info("{quoted}")'))
        shape[name] = [
            [str(col[1]), str(col[2] or "").strip().upper(), int(col[5] or 0), bool(col[3])]
            for col in columns
        ]
    return shape


def fingerprint(shape: Mapping[str, Any]) -> str:
    """A stable digest of a shape: the same tables and columns give the same digest, in any order."""
    canonical = json.dumps(shape, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _column(spec: list[Any]) -> str:
    _name, declared, primary, not_null = spec
    parts = [declared or "untyped"]
    if primary:
        parts.append("primary key")
    if not_null:
        parts.append("not null")
    return " ".join(parts)


def difference(was: Mapping[str, Any] | None, now: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What changed from ``was`` to ``now``, one item per table or column, in a stable order.

    A table or column added or removed, a column whose type, key or nullability
    changed, and columns reordered with none of those. ``was`` None is no
    recorded baseline, one item saying so.
    """
    if was is None:
        return [{"change": "no recorded fingerprint", "table": None, "column": None,
                 "was": None, "now": f"{len(now)} tables"}]
    items: list[dict[str, Any]] = []

    def item(change: str, table: str, column: str | None, before: Any, after: Any) -> None:
        items.append(
            {"change": change, "table": table, "column": column, "was": before, "now": after}
        )

    for table in sorted(set(was) | set(now)):
        if table not in now:
            item("table removed", table, None, f"{len(was[table])} columns", None)
            continue
        if table not in was:
            item("table added", table, None, None, f"{len(now[table])} columns")
            continue
        before = {spec[0]: spec for spec in was[table]}
        after = {spec[0]: spec for spec in now[table]}
        for column in sorted(set(before) | set(after)):
            if column not in after:
                item("column removed", table, column, _column(before[column]), None)
            elif column not in before:
                item("column added", table, column, None, _column(after[column]))
            elif list(before[column]) != list(after[column]):
                item("column changed", table, column, _column(before[column]),
                     _column(after[column]))
        if not any(entry["table"] == table for entry in items) and [
            spec[0] for spec in was[table]
        ] != [spec[0] for spec in now[table]]:
            item("columns reordered", table, None, None, None)
    return items


def describe(items: list[dict[str, Any]], *, limit: int = 8) -> str:
    """The difference in one line, the first ``limit`` items and a count of the rest."""
    named = []
    for entry in items[:limit]:
        where = ".".join(part for part in (entry["table"], entry["column"]) if part)
        named.append(f"{entry['change']} {where}".strip())
    rest = len(items) - limit
    return "; ".join(named) + (f"; and {rest} more" if rest > 0 else "")


# ---------------------------------------------------------------------------
# The record, installation state
# ---------------------------------------------------------------------------


@dataclass
class Record:
    """The baseline fingerprint, the versions accepted against it, and those refused.

    ``unreadable`` names why a file present could not be read; such a record
    has no baseline, and no automatic path writes over it.
    """

    baseline: dict[str, Any] | None = None
    accepted: dict[str, dict[str, Any]] = field(default_factory=dict)
    refused: dict[str, dict[str, Any]] = field(default_factory=dict)
    unreadable: str | None = None

    def accepted_against_baseline(self, version: str) -> dict[str, Any] | None:
        """The acceptance of ``version`` when its fingerprint is the baseline's, else None."""
        entry = self.accepted.get(version)
        if entry is None or self.baseline is None:
            return None
        return entry if entry.get("fingerprint") == self.baseline.get("fingerprint") else None


def _is_shape(value: Any) -> bool:
    """True for a shape as :func:`schema_shape` writes it: each table a list of four field columns."""
    return isinstance(value, dict) and all(
        isinstance(columns, list)
        and all(isinstance(column, list) and len(column) == 4 for column in columns)
        for columns in value.values()
    )


def baseline_absence(record: Record) -> str:
    """Why ``record`` gives no baseline to judge an update by, in one clause."""
    if record.unreadable is not None:
        return f"the rekordbox version record could not be read ({record.unreadable})"
    return "no database fingerprint is recorded to judge the update by"


def record_path() -> Path:
    """Where the record lives, resolved at call time."""
    return config.state_path(STATE_KEY)


def load_record() -> Record:
    """The record, an empty one when there is no file, an ``unreadable`` one when it cannot be read."""
    path = record_path()
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return Record()
    except OSError as exc:
        return Record(unreadable=f"{path}: {exc}")
    try:
        data = json.loads(raw)
        if not isinstance(data, dict) or data.get("format") != RECORD_FORMAT:
            raise ValueError(f"not a format {RECORD_FORMAT} record")
        baseline = data.get("baseline")
        accepted = data.get("accepted", {})
        refused = data.get("refused", {})
        if baseline is not None and not (
            isinstance(baseline, dict) and isinstance(baseline.get("fingerprint"), str)
        ):
            raise ValueError("the baseline carries no fingerprint")
        if baseline is not None and not _is_shape(baseline.get("shape")):
            raise ValueError("the baseline's tables and columns are not readable")
        if not isinstance(accepted, dict) or not isinstance(refused, dict):
            raise ValueError("the accepted and refused versions are not tables")
        if not all(isinstance(entry, dict) for entry in (*accepted.values(), *refused.values())):
            raise ValueError("a version's entry is not a table")
    except ValueError as exc:
        return Record(unreadable=f"{path}: {exc}")
    return Record(baseline=baseline, accepted=accepted, refused=refused)


def save_record(record: Record) -> None:
    """Write the record whole and atomically. Raises :class:`OSError`; refuses an unreadable one."""
    if record.unreadable is not None:
        raise OSError(f"the version record is unreadable and is not written over: {record.unreadable}")
    payload = {
        "format": RECORD_FORMAT,
        "baseline": record.baseline,
        "accepted": record.accepted,
        "refused": record.refused,
    }
    text = json.dumps(payload, sort_keys=True, indent=2) + "\n"
    config.atomic_write_bytes(text.encode("utf-8"), record_path())


def _save_quietly(record: Record, what: str) -> None:
    """Save, or warn: an automatic record that cannot be written costs one more probe, never a write."""
    try:
        save_record(record)
    except OSError as exc:
        logger.warning("the rekordbox version record could not be written (%s): %s", what, exc)


def baseline_entry(version: str, shape: Shape, source: str) -> dict[str, Any]:
    """A baseline: the version it was read under, its fingerprint and shape, when and how."""
    return {
        "app_version": version,
        "fingerprint": fingerprint(shape),
        "shape": shape,
        "recorded_on": _today(),
        "source": source,
    }


# ---------------------------------------------------------------------------
# The probe, on a disposable copy
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Probe:
    """The five results for one installed version, and the copy's shape when it was read."""

    version: str
    checks: Mapping[str, str]
    shape: Shape | None = None
    items: tuple[dict[str, Any], ...] = ()

    @property
    def failed(self) -> str | None:
        """The first check that failed, or None when none did; a check not run is not a failure."""
        return next(
            (name for name in CHECKS if self.checks.get(name) not in (OK, NOT_RUN)), None
        )

    @property
    def passed(self) -> bool:
        """All five read ok; a check not run is never a pass."""
        return all(self.checks.get(name) == OK for name in CHECKS)

    @property
    def fingerprint(self) -> str | None:
        return None if self.shape is None else fingerprint(self.shape)


def probe(
    source: Path | str,
    version: str,
    *,
    baseline: Mapping[str, Any] | None,
    cfg: config.Config | None = None,
) -> Probe:
    """Run the five checks on a disposable copy of ``source``, never on the file itself.

    REFUSES WHILE REKORDBOX OR ITS AGENT RUNS, BEFORE COPYING, since the copy
    would be torn; a missing file refuses by the open's own causes, and a
    drifted binding by its own pin. Every later result is recorded, never
    raised: a key that does not open leaves the other four not run.
    """
    writer = _writer()
    writer.assert_rekordbox_closed("copying the database to probe a rekordbox update")
    writer.require_present(Path(source))
    writer.assert_binding_version(cfg)
    with writer.disposable_copy(source) as copied:
        return _probe_copy(copied, version, baseline=baseline, cfg=cfg)


def _probe_copy(
    copied: Path, version: str, *, baseline: Mapping[str, Any] | None, cfg: config.Config | None
) -> Probe:
    from pyrekordbox import Rekordbox6Database
    from sqlalchemy import text

    writer = _writer()
    checks = dict.fromkeys(CHECKS, NOT_RUN)
    db = None
    try:
        with writer._binding_probe(strict=False), writer.registry_buffer_kept():
            db = Rekordbox6Database(path=str(copied), unlock=writer.unlock_needed(copied))
        db.session.execute(text("SELECT count(*) FROM sqlite_master")).scalar()
    except Exception as exc:  # noqa: BLE001 - any failure to open or read is the key's
        checks["key"] = f"failed: {exc}"
        if db is not None:
            writer.close_db(db)
        return Probe(version=version, checks=checks)
    checks["key"] = OK
    shape: Shape | None = None
    items: list[dict[str, Any]] = []
    try:
        pinned = writer.pinned_db_version(cfg)
        try:
            found = writer.db_schema_version(db)
            checks["db_version"] = (
                OK if found == pinned
                else f"failed: the database stores {found!r} and the schema pin is {pinned!r}"
            )
        except Exception as exc:  # noqa: BLE001 - an unreadable property table is a migration
            checks["db_version"] = f"failed: the schema version could not be read: {exc}"
        try:
            verdict = db.session.execute(text("PRAGMA integrity_check")).scalar()
            checks["integrity"] = OK if str(verdict).lower() == "ok" else f"failed: {verdict}"
        except Exception as exc:  # noqa: BLE001 - a check that cannot run did not pass
            checks["integrity"] = f"failed: {exc}"
        try:
            db.get_local_usn()
            db.get_content().first()
            checks["canary"] = OK
        except Exception as exc:  # noqa: BLE001 - any read failure means incompatible
            checks["canary"] = f"failed: {exc}"
        try:
            shape = schema_shape(db)
            if baseline is None:
                checks["fingerprint"] = "failed: no fingerprint is recorded to compare against"
                items = difference(None, shape)
            elif fingerprint(shape) == baseline.get("fingerprint"):
                checks["fingerprint"] = OK
            else:
                items = difference(baseline.get("shape"), shape) if baseline.get("shape") else []
                checks["fingerprint"] = (
                    f"failed: {describe(items)}" if items
                    else "failed: the fingerprint differs from the recorded one"
                )
        except Exception as exc:  # noqa: BLE001 - an unreadable schema matches nothing
            checks["fingerprint"] = f"failed: the schema could not be read: {exc}"
    finally:
        writer.close_db(db)
    return Probe(version=version, checks=checks, shape=shape, items=tuple(items))


def probe_refusal(
    result: Probe, *, pinned: str | None, since_accepted: bool = False
) -> CratekitError:
    """The refusal for a probe with a failed check, naming it and, for a fingerprint, the difference.

    ``since_accepted`` is the open of a version accepted earlier whose live
    database no longer reads as it did; no copy was made at that open.
    """
    failed = result.failed or "fingerprint"
    how = (
        "was accepted earlier, and the database it opens no longer matches: "
        if since_accepted
        else "and a probe of a disposable copy of the database refused it: "
    )
    message = (
        f"the installed rekordbox application is version {result.version!r}, not the "
        f"recorded pin {pinned!r}, {how}the {failed} check {result.checks.get(failed)}"
    )
    return _writer()._unavailable(
        "app-version-probe-refused",
        message,
        remedy=REMEDY_BY_CHECK[failed],
        detail={
            "installed": result.version,
            "pinned": pinned,
            "failed_check": failed,
            "checks": dict(result.checks),
            "difference": [dict(entry) for entry in result.items],
        },
    )


# ---------------------------------------------------------------------------
# The three points the writer calls: the open's pin, after the open, after a commit
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class OpenedUnder:
    """The installed version a write intent open passed under, and the fingerprint it was accepted at."""

    version: str
    pinned: bool
    fingerprint: str | None = None


#: Each write handle's version, remembered for its commit; weak, so a closed handle leaves.
_OPENED: "weakref.WeakKeyDictionary[Any, OpenedUnder]" = weakref.WeakKeyDictionary()


def admit(
    found: str, *, pinned: str, path: Path | str, cfg: config.Config | None
) -> OpenedUnder | None:
    """Let ``found``, which is not the pin, through when the database is the one validated.

    None when there is no baseline to judge by, and the caller refuses as
    before. A version accepted against the current baseline is let through with
    no copy. Otherwise the probe runs: all five ok records the version
    accepted and unconfirmed; any failure records it refused and raises.
    """
    record = load_record()
    if record.baseline is None:
        return None
    entry = record.accepted_against_baseline(found)
    if entry is not None:
        return OpenedUnder(found, pinned=False, fingerprint=str(entry["fingerprint"]))
    result = probe(path, found, baseline=record.baseline, cfg=cfg)
    today = _today()
    if result.passed:
        record.accepted[found] = {
            "accepted_on": today,
            "against": record.baseline.get("app_version"),
            "fingerprint": result.fingerprint,
            "checks": dict(result.checks),
            "confirmed_on": None,
            "by": "probe",
        }
        record.refused.pop(found, None)
        _save_quietly(record, f"accepting {found}")
        return OpenedUnder(found, pinned=False, fingerprint=result.fingerprint)
    record.refused[found] = {
        "probed_on": today,
        "failed_check": result.failed,
        "checks": dict(result.checks),
        "difference": [dict(entry) for entry in result.items],
    }
    _save_quietly(record, f"refusing {found}")
    raise probe_refusal(result, pinned=pinned)


def after_write_open(db: Any, opened: OpenedUnder | None, *, pinned: str | None = None) -> None:
    """Remember the handle for its commit, and hold an accepted version to its fingerprint.

    Under an accepted version the LIVE handle's fingerprint must be the one it
    was accepted at, so a database changed since the probe refuses; read
    through the handle already open, never a second open of the file. The
    version leaves ``accepted`` for ``refused`` then, so doctor fails it and
    the next open, or the accept verb, probes it again.
    """
    if opened is None:
        return
    try:
        _OPENED[db] = opened
    except TypeError:
        pass
    if opened.pinned:
        return
    unrun = dict.fromkeys(CHECKS, NOT_RUN)
    try:
        shape = schema_shape(db)
    except Exception as exc:  # noqa: BLE001 - a schema that cannot be read matches nothing
        checks = {**unrun, "fingerprint": f"failed: the schema could not be read: {exc}"}
        result = Probe(opened.version, checks)
        _withdraw(result)
        raise probe_refusal(result, pinned=pinned, since_accepted=True) from exc
    if fingerprint(shape) == opened.fingerprint:
        return
    baseline = load_record().baseline
    items = difference(baseline.get("shape"), shape) if baseline and baseline.get("shape") else []
    detail = describe(items) if items else "the fingerprint differs from the one it was accepted at"
    result = Probe(opened.version, {**unrun, "fingerprint": f"failed: {detail}"}, shape, tuple(items))
    _withdraw(result)
    raise probe_refusal(result, pinned=pinned, since_accepted=True)


def _withdraw(result: Probe) -> None:
    """Move an accepted version whose database changed since to ``refused``; a lost write warns."""
    record = load_record()
    if record.unreadable is not None:
        return
    record.accepted.pop(result.version, None)
    record.refused[result.version] = {
        "probed_on": _today(),
        "failed_check": result.failed,
        "checks": dict(result.checks),
        "difference": [dict(entry) for entry in result.items],
    }
    _save_quietly(record, f"withdrawing {result.version}")


def after_commit(db: Any) -> None:
    """After a commit that LANDED: confirm an accepted version, or record the pinned version's baseline.

    Never raises, since the commit has landed: a record that cannot be written
    is a warning. A handle that was not opened for a write under a located
    version records nothing.
    """
    try:
        opened = _OPENED.get(db)
    except TypeError:
        return
    if opened is None:
        return
    try:
        record = load_record()
        if record.unreadable is not None:
            logger.warning("the rekordbox version record is unreadable: %s", record.unreadable)
            return
        if opened.pinned:
            if record.baseline is None:
                record.baseline = baseline_entry(opened.version, schema_shape(db), "first write")
                save_record(record)
            return
        entry = record.accepted.get(opened.version)
        if entry is not None and not entry.get("confirmed_on"):
            entry["confirmed_on"] = _today()
            save_record(record)
    except Exception as exc:  # noqa: BLE001 - the commit landed; a lost record costs one probe
        logger.warning("the rekordbox version record was not updated after a commit: %s", exc)


# ---------------------------------------------------------------------------
# The accept verb's half: the same probe, its difference shown at a gate
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Acceptance:
    """What accepting the installed version would record, or nothing when there is nothing to do."""

    installed: str
    pinned: str | None
    result: Probe | None
    baseline_fingerprint: str | None
    replaces_unreadable: str | None = None

    @property
    def nothing_to_do(self) -> bool:
        return self.result is None

    @property
    def needs_a_person(self) -> bool:
        """True when recording changes what writes are judged by: a fingerprint off, or a record replaced."""
        if self.result is None:
            return False
        return self.result.checks.get("fingerprint") != OK or self.replaces_unreadable is not None

    @property
    def items(self) -> tuple[dict[str, Any], ...]:
        """What a person reads at the gate: the difference, and anything replaced unseen otherwise."""
        if self.result is None:
            return ()
        shown = list(self.result.items)
        if self.result.checks.get("fingerprint") != OK and not shown:
            shown.append({"change": "fingerprint differs", "table": None, "column": None,
                          "was": self.baseline_fingerprint, "now": self.result.fingerprint})
        if self.replaces_unreadable is not None:
            shown.append({"change": "unreadable record replaced", "table": None, "column": None,
                          "was": self.replaces_unreadable, "now": None})
        return tuple(shown)


def prepare_acceptance(cfg: config.Config) -> Acceptance:
    """Probe the installed version against the baseline, refusing what no person may accept.

    Nothing to do when the installed version is the pin or already accepted
    against a recorded baseline. A key that does not open, a changed
    ``DBVersion``, a failed integrity check or canary refuses here as at the
    open: a migrated schema is a code change, not a pin move. Only a
    fingerprint that differs, or none recorded, reaches the gate.
    """
    writer = _writer()
    found = writer.read_installed_app_version(cfg=cfg)
    pinned = cfg.rekordbox.pinned_app_version
    if found is None:
        raise writer._unavailable(
            "app-version-unlocated",
            "the installed rekordbox application could not be located, so there is "
            "no version to probe or record",
            detail={"pinned": pinned},
        )
    record = load_record()
    if record.baseline is not None and found == pinned:
        return Acceptance(found, pinned, None, record.baseline.get("fingerprint"))
    # Probed even when the record says accepted: the record alone cannot tell a
    # database changed since, and answering nothing to do there is a dead end.
    result = probe(writer.live_db_path(cfg), found, baseline=record.baseline, cfg=cfg)
    if result.shape is None or any(
        result.checks[name] != OK for name in CHECKS if name != "fingerprint"
    ):
        # A schema the copy could not be read for has nothing to record.
        raise probe_refusal(result, pinned=pinned)
    if result.passed and record.accepted_against_baseline(found) is not None:
        return Acceptance(found, pinned, None, record.baseline.get("fingerprint"))
    return Acceptance(
        found,
        pinned,
        result,
        None if record.baseline is None else record.baseline.get("fingerprint"),
        record.unreadable,
    )


def record_acceptance(acceptance: Acceptance) -> None:
    """Record the probed shape as the baseline and the installed version as accepted. Raises OSError.

    An unreadable record is replaced whole, since the gate named it (the
    verb shows it as an item and its digest covers it). The
    installed version, when not the pin, is accepted unconfirmed.
    """
    result = acceptance.result
    if result is None or result.shape is None:
        return
    record = load_record()
    if record.unreadable is not None:
        record = Record()
    previous = None if record.baseline is None else record.baseline.get("app_version")
    record.baseline = baseline_entry(acceptance.installed, result.shape, "accept")
    if acceptance.installed != acceptance.pinned:
        record.accepted[acceptance.installed] = {
            "accepted_on": _today(),
            "against": previous,
            "fingerprint": result.fingerprint,
            "checks": dict(result.checks),
            "confirmed_on": None,
            "by": "accept",
        }
    record.refused.pop(acceptance.installed, None)
    save_record(record)
