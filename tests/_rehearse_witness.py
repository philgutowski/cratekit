"""What a test reads of the live library around a rehearsal, and of the area it left (U1138).

Measured here, never by the code under test: the live database file set's bytes
hashed, every file under the live library state folder hashed, the rehearsal
areas' own root left out, and whether any area half is still on disk. And a
gated verb's two acts, answered over the digest its gate showed (U1180).
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from cratekit.core import config
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rehearsal, rehearsal_verbs
from tests.cli_drive import drive


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def live(cfg: config.Config) -> dict[str, str]:
    """Every live database file and live library state file, by path, hashed."""
    database = Path(cfg.library.db_path)
    found = {
        str(one): _digest(one)
        for one in database.parent.iterdir()
        if one.is_file() and one.name.startswith(database.name)
    }
    state = config.library_state_dir(cfg)
    areas = state / "rehearsals"
    for one in sorted(state.rglob("*")):
        if one.is_file() and not one.is_relative_to(areas):
            found[str(one)] = _digest(one)
    return found


def areas_left(cfg: config.Config) -> list[str]:
    """Every rehearsal area half still on disk: a folder under either root, the
    proven verbs' records aside."""
    roots = (config.library_state_dir(cfg) / "rehearsals", config.state_path("rehearsals"))
    return sorted(
        str(one)
        for root in roots
        if root.is_dir()
        for one in root.iterdir()
        if one.is_dir() and one.name != "proven"
    )


def live_but_kept(cfg: config.Config) -> dict[str, str]:
    """:func:`live`, with an area half a failed rehearsal kept on the volume left out."""
    kept = rehearsal.volume_root(cfg)
    return {key: held for key, held in live(cfg).items() if not Path(key).is_relative_to(kept)}


def music(cfg: config.Config) -> dict[str, tuple[int, int]]:
    """Every file and folder under the live music folder, by path, with its inode and time."""
    root = Path(cfg.library.root) / cfg.library.music_dir
    return {str(one): (one.stat().st_ino, one.stat().st_mtime_ns) for one in sorted(root.rglob("*"))}


def volume_areas(cfg: config.Config) -> list[str]:
    """Every volume half of a rehearsal still on disk."""
    root = rehearsal.volume_root(cfg)
    return sorted(one.name for one in root.iterdir()) if root.is_dir() else []


def answered(verb: list[str], gate: str, *, actor: str = "session") -> tuple[int, dict, dict]:
    """The gate shown, answered ``apply`` by ``actor`` over the digest shown, then the
    acting drive: its code, its envelope and what the gate showed."""
    code, refused = drive(verb)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    detail = refused["cause"]["detail"]
    assert detail["gate"] == gate, detail
    run_id, shown = refused["run_id"], detail["shown"]
    code, said = drive([
        "run", "decide", run_id, gate, "apply", "--actor", actor,
        "--expect-digest", shown["digest"],
    ])
    assert code == int(ExitCode.OK), said
    code, acted = drive(["--run", run_id, *verb])
    return code, acted, shown


def refused_unrehearsed(outcome: tuple[int, dict, dict], command: str) -> None:
    """The apply was refused by the rule, naming ``command`` as what rehearses it."""
    code, acted, shown = outcome
    assert code != int(ExitCode.OK), acted
    assert acted["cause"]["reason"] == rehearsal_verbs.REHEARSAL_REQUIRED, acted
    assert f"rehearse it with {command}, then" in acted["cause"]["message"]
    assert shown["rehearsal_verdict"]["verdict"] != rehearsal_verbs.VERDICT_EQUAL
