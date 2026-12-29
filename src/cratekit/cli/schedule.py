"""``crate schedule``: the night pass on launchd, installed, read and removed (U295).

``install [--at HH:MM]`` writes one launchd user agent and bootstraps it into
``gui/<uid>``, replacing any agent already there, at any hour of the day;
``show`` reads it back with when it next runs (U1074);
``remove`` boots it out and deletes the plist. The agent runs exactly the
absolute ``crate`` with ``sync night`` and nothing else, so every limit is the
night verb's own. Only the person's own LaunchAgents directory and GUI domain
are touched, and all three verbs refuse root. ``show --swipe-serve`` and
``remove --swipe-serve`` read and remove the swipe service's login item instead
(U1008, :mod:`cratekit.cli.swipe_login`), so it stays reachable with the swipe
module switched off.

Install and remove hold the staging lock while booting out, so a night in
progress is never cut short. Success means the plist is written and launchd
reads it loaded; anything less is refused and the plist removed once launchd
reads it absent. The plist carries a fixed ``PATH``, the configuration, state
and provider gate directories as the install resolved them, and the overrides
set at the install, all absolute, never a credential. :func:`launchctl` is the
one place a process starts on launchd's behalf, replaced in every test;
:func:`crate_version` is the other, the agents' own ``crate --version``, which
``show`` and ``crate doctor`` read to warn when the night runs an older copy
than the one in use (U1157).
"""

from __future__ import annotations

import argparse
import os
import plistlib
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

import cratekit
from cratekit.cli import night_retry, output, registry, sync_night
from cratekit.cli.output import Envelope
from cratekit.core import binaries, config, staging_lock
from cratekit.core.cause import Outcome, refuse
from cratekit.core.exit_codes import Remedy

if TYPE_CHECKING:  # pragma: no cover - import cycle avoidance for typing only
    from cratekit.cli import Context

_ORIGIN = ("cli.schedule",)

#: The agent's launchd label, and the plist's file name.
LABEL = "cratekit.sync-night"
PLIST_NAME = f"{LABEL}.plist"

#: The words the agent runs after the absolute ``crate``. Exactly these.
NIGHT_ARGV: tuple[str, ...] = ("sync", "night")

#: The retry agent a firing refused for no internet or a drive away writes (U1140): its label,
#: its plist's file name, and the words it runs after the absolute ``crate``.
RETRY_LABEL = f"{LABEL}-retry"
RETRY_PLIST_NAME = f"{RETRY_LABEL}.plist"
RETRY_ARGV: tuple[str, ...] = (*NIGHT_ARGV, "--retry")

#: The one platform with launchd.
MACOS = "darwin"

#: The default firing, local time: deep in the night and off the hour.
DEFAULT_AT: tuple[int, int] = (3, 17)

#: The declared state entry the agent's output is appended to.
LOG_KEY = "schedule_log"

#: launchctl, by its absolute path, so no PATH is read to find it.
LAUNCHCTL = "/bin/launchctl"

#: How long one launchctl call may take before it is read as failed.
LAUNCHCTL_TIMEOUT = 60

#: What ``launchctl print`` answers for a service launchd does not have.
NOT_LOADED_CODE = 113
# launchd answers a bootout before the agent has gone (R-2297), so a read after
# one is repeated every SETTLE_EVERY seconds, at most SETTLE_READS more times.
SETTLE_EVERY = 0.25
SETTLE_READS = 20

#: The system's own directories, last on the agent's PATH.
SYSTEM_PATH: tuple[str, ...] = ("/usr/bin", "/bin", "/usr/sbin", "/sbin")

def resolved_names() -> tuple[str, ...]:
    """The directories an agent always carries, read when asked, never at import."""
    return (config.ENV_CONFIG_DIR, config.ENV_STATE_DIR, config.ENV_PROVIDER_GATE_DIR)


def override_names() -> tuple[str, ...]:
    """The location overrides an agent carries only when set at the install."""
    return (config.ENV_LIBRARY_ROOT, config.ENV_DOWNLOAD_STAGING, config.ENV_ISRC_CACHE_DIR)


def carried_names() -> tuple[str, ...]:
    """Every location name an agent may carry."""
    return (*resolved_names(), *override_names())


def binary_names() -> tuple[str, ...]:
    """The per binary overrides an agent carries when set, one per known binary."""
    known = (*binaries.INSTALLABLE_BINARIES, *sorted(binaries.PLATFORM_BINARIES))
    return tuple(sorted({binaries.env_var(name) for name in known}))


def allowed_names() -> frozenset[str]:
    """Every environment name an agent's plist may hold."""
    return frozenset({"PATH", *carried_names(), *binary_names()})


#: Every key the agent's plist holds, and nothing else.
PLIST_KEYS: frozenset[str] = frozenset(
    {
        "Label",
        "ProgramArguments",
        "StartCalendarInterval",
        "StandardOutPath",
        "StandardErrorPath",
        "EnvironmentVariables",
        "RunAtLoad",
    }
)

#: The plist's mode: the person's own, read by launchd as them.
PLIST_MODE = 0o600


# ---------------------------------------------------------------------------
# The seams: the platform, the directory, the one process
# ---------------------------------------------------------------------------


def now() -> datetime:
    """The local time now, the one reading of the clock, so the suite can hold it."""
    return datetime.now().astimezone()


def platform() -> str:
    """The running platform. The one reading of it, so the suite can name it."""
    return sys.platform


def uid() -> int:
    """The person's user id, whose GUI domain the agent is loaded into."""
    return os.getuid()


def launch_agents_dir() -> Path:
    """The person's own LaunchAgents directory, the one place it is resolved."""
    return Path.home() / "Library" / "LaunchAgents"


def plist_path() -> Path:
    return launch_agents_dir() / PLIST_NAME


def retry_plist_path() -> Path:
    return launch_agents_dir() / RETRY_PLIST_NAME


def log_path() -> Path:
    return _absolute(config.state_path(LOG_KEY))


def _absolute(path: Path | str) -> Path:
    """Made absolute without resolving links, so it names what the install meant."""
    return Path(os.path.abspath(path))


@dataclass(frozen=True, slots=True)
class Answer:
    """What one launchctl call answered: its exit code and its own words."""

    code: int
    words: str

    @property
    def ok(self) -> bool:
        return self.code == 0


def launchctl(*args: str) -> Answer:
    """Run launchctl once, the only place this module starts a process.

    A launchctl that cannot start or times out answers a failure rather than
    raising, so every caller refuses through one path.
    """
    import subprocess  # noqa: PLC0415 - confined to the one seam

    try:
        done = subprocess.run(  # noqa: S603 - an absolute path and fixed words
            [LAUNCHCTL, *args],
            capture_output=True,
            text=True,
            timeout=LAUNCHCTL_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return Answer(code=-1, words=f"launchctl could not be run ({exc})")
    words = " ".join(part.strip() for part in (done.stderr, done.stdout) if part.strip())
    return Answer(code=done.returncode, words=words)


def _domain() -> str:
    return f"gui/{uid()}"


def _service(label: str = LABEL) -> str:
    return f"{_domain()}/{label}"


# ---------------------------------------------------------------------------
# What launchd holds
# ---------------------------------------------------------------------------

LOADED = "loaded"
NOT_LOADED = "not loaded"
UNKNOWN = "unknown"


def loaded(label: str = LABEL) -> tuple[str, Answer]:
    """Whether launchd holds the agent named ``label``: loaded, not loaded, or unknown.

    Only ``launchctl print``'s not found code reads as not loaded; any other
    failure is unknown, never absent.
    """
    answer = launchctl("print", _service(label))
    if answer.ok:
        return LOADED, answer
    if answer.code == NOT_LOADED_CODE:
        return NOT_LOADED, answer
    return UNKNOWN, answer


def pause(seconds: float) -> None:
    """Wait between reads, the one place this module sleeps; every test replaces it."""
    time.sleep(seconds)


def settled(label: str = LABEL) -> tuple[str, Answer]:
    """:func:`loaded` after a bootout, read again while launchd still holds it.

    Stops at the first not loaded or unknown, or after :data:`SETTLE_READS`
    more reads; unknown is never waited out into absent (R-2297).
    """
    state, answer = loaded(label)
    for _read in range(SETTLE_READS):
        if state != LOADED:
            break
        pause(SETTLE_EVERY)
        state, answer = loaded(label)
    return state, answer


# ---------------------------------------------------------------------------
# The plist
# ---------------------------------------------------------------------------


def crate_path() -> Path:
    """The absolute ``crate`` running this install, else the one beside the interpreter.

    Not resolved through links, so an agent naming a link follows an upgrade.
    """
    started_as = Path(sys.argv[0]) if sys.argv and sys.argv[0] else None
    if started_as is not None and started_as.name == "crate":
        return Path(os.path.abspath(started_as))
    return Path(os.path.abspath(Path(sys.executable).parent / "crate"))


def crate_runs(path: Path | str) -> bool:
    """Whether ``path`` is an absolute executable file launchd can start."""
    found = Path(path)
    return found.is_absolute() and found.is_file() and os.access(found, os.X_OK)


def _resolved_crate() -> Path:
    found = crate_path()
    if not crate_runs(found):
        raise refuse(
            "schedule-crate-unresolved",
            f"the crate this install would schedule, {found}, is not an executable "
            "file, so the night's agent would run nothing",
            steps=("run crate schedule install from the crate you installed",),
            origin=_ORIGIN,
            detail={"crate": str(found)},
        )
    return found


def environment(crate: Path) -> dict[str, str]:
    """The agent's whole environment, every value absolute, never a credential."""
    source = os.environ
    path: list[str] = []
    # The directories the install found each binary in, so it is found at night.
    found = (binaries.find(name) for name in binaries.INSTALLABLE_BINARIES)
    found_in = [str(_absolute(Path(hit).parent)) for hit in found if hit]
    for directory in (
        str(crate.parent), *found_in, *(str(d) for d in binaries.fallback_dirs()), *SYSTEM_PATH
    ):
        if directory not in path:
            path.append(directory)
    carried = {"PATH": os.pathsep.join(path)}
    resolved = (config.config_dir(), config.installation_state_dir(), config.provider_gate_dir())
    for name, directory in zip(resolved_names(), resolved, strict=True):
        carried[name] = str(_absolute(directory))
    for name in (*override_names(), *binary_names()):
        value = source.get(name)
        if value:
            carried[name] = str(_absolute(value))
    return carried


def agent(crate: Path, at: tuple[int, int], log: Path, env: Mapping[str, str]) -> dict[str, Any]:
    """The agent's plist, as a mapping. Frozen: these keys, and these only."""
    hour, minute = at
    return {
        "Label": LABEL,
        "ProgramArguments": [str(crate), *NIGHT_ARGV],
        "StartCalendarInterval": {"Hour": hour, "Minute": minute},
        "StandardOutPath": str(log),
        "StandardErrorPath": str(log),
        "EnvironmentVariables": dict(env),
        "RunAtLoad": False,
    }


def retry_agent(
    crate: str, at: Sequence[datetime], log: str, env: Mapping[str, str]
) -> dict[str, Any]:
    """The retry agent's plist (U1140): the night's own keys, ``--retry``, and one
    calendar slot per retry, each a month, day, hour and minute, never at load."""
    return {
        "Label": RETRY_LABEL,
        "ProgramArguments": [crate, *RETRY_ARGV],
        "StartCalendarInterval": [
            {"Month": slot.month, "Day": slot.day, "Hour": slot.hour, "Minute": slot.minute}
            for slot in at
        ],
        "StandardOutPath": log,
        "StandardErrorPath": log,
        "EnvironmentVariables": dict(env),
        "RunAtLoad": False,
    }


@dataclass(frozen=True, slots=True)
class Installed:
    """An installed plist, read back, with every way it differs from this build's agent."""

    at: tuple[int, int] | None
    crate: str | None
    program: tuple[str, ...]
    log: str | None
    environment: dict[str, str]
    problems: tuple[str, ...]

    @property
    def runs_the_night(self) -> bool:
        return not self.problems


def _interval(value: Any) -> tuple[int, int] | None:
    if not isinstance(value, dict) or set(value) != {"Hour", "Minute"}:
        return None
    hour, minute = value["Hour"], value["Minute"]
    if type(hour) is not int or type(minute) is not int:
        return None
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return hour, minute


def _load_plist(target: Path, label: str, what: str) -> dict[str, Any] | None:
    """The plist at ``target`` labelled ``label``, None when absent, ``ValueError`` otherwise."""
    try:
        data = target.read_bytes()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise ValueError(f"{target} could not be read ({exc})") from None
    try:
        document = plistlib.loads(data)
    except Exception:  # noqa: BLE001 - plistlib raises several unrelated types
        raise ValueError(f"{target} is not a property list") from None
    if not isinstance(document, dict) or document.get("Label") != label:
        raise ValueError(f"{target} is not {what}")
    return document


def read_agent(path: Path | None = None) -> Installed | None:
    """The installed plist, None when there is none, ``ValueError`` when unreadable.

    Every difference from the plist this build writes is a problem, judged by
    what launchd will do, and any problem fails ``show``.
    """
    target = path if path is not None else plist_path()
    document = _load_plist(target, LABEL, "the night pass's agent")
    if document is None:
        return None
    problems: list[str] = []
    keys = set(document)
    if keys != PLIST_KEYS:
        extra, missing = sorted(keys - PLIST_KEYS), sorted(PLIST_KEYS - keys)
        problems.append(
            "its keys differ from the agent this build writes"
            + (f", adding {', '.join(extra)}" if extra else "")
            + (f", missing {', '.join(missing)}" if missing else "")
        )
    raw = document.get("ProgramArguments")
    program = tuple(str(part) for part in raw) if isinstance(raw, list) else ()
    crate = program[0] if program else None
    if not (
        isinstance(raw, list)
        and all(isinstance(part, str) for part in raw)
        and program[1:] == NIGHT_ARGV
        and crate is not None
        and Path(crate).name == "crate"
    ):
        problems.append(f"it runs {' '.join(program) or 'nothing'}, not crate sync night")
    if crate is not None and not crate_runs(crate):
        problems.append(f"the crate it runs, {crate}, is not an executable file")
    if document.get("RunAtLoad") is not False:
        problems.append("it runs when it is loaded, not only at night")
    at = _interval(document.get("StartCalendarInterval"))
    if at is None:
        problems.append("its calendar is not one time each day")
    log = document.get("StandardOutPath")
    if not (isinstance(log, str) and Path(log).is_absolute() and document.get("StandardErrorPath") == log):
        problems.append("its output does not go to one absolute log")
    raw_env = document.get("EnvironmentVariables")
    env = (
        {str(k): str(v) for k, v in raw_env.items()} if isinstance(raw_env, dict) else {}
    )
    if not isinstance(raw_env, dict) or not all(isinstance(v, str) for v in raw_env.values()):
        problems.append("its environment is not a set of names and values")
    unknown = sorted(set(env) - allowed_names())
    if unknown:
        problems.append(f"its environment carries {', '.join(unknown)}, which this build never does")
    # The directories install always carries, each absolute, and the log in its state.
    absent = [name for name in ("PATH", *resolved_names()) if not env.get(name)]
    if absent:
        problems.append(f"its environment is missing {', '.join(absent)}")
    relative = sorted(
        name for name, value in env.items()
        if name != "PATH" and name in allowed_names() and not Path(value).is_absolute()
    )
    if relative:
        problems.append(f"its environment names {', '.join(relative)} relative to nowhere")
    state = env.get(config.ENV_STATE_DIR)
    if state and isinstance(log, str):
        expected = Path(state) / config.state_file(LOG_KEY).relative
        if Path(log) != expected:
            problems.append(f"its log is {log}, not {expected} in the state it carries")
    return Installed(
        at=at,
        crate=crate,
        program=program,
        log=log if isinstance(log, str) else None,
        environment=env,
        problems=tuple(problems),
    )


# ---------------------------------------------------------------------------
# The version each agent runs (U1157)
# ---------------------------------------------------------------------------

#: How long an agent's ``crate --version`` may take before it reads as cannot report.
VERSION_TIMEOUT = 10.0

#: The most of ``crate --version``'s answer kept; the rest is read and dropped.
VERSION_READ_LIMIT = 200

#: The row each agent's version is said in, by ``show`` and by ``crate doctor``.
NIGHT_VERSION_KEY = "schedule.night_version"
RETRY_VERSION_KEY = "schedule.retry_version"

WARN = "warn"
INFO = "info"


def running_version() -> str:
    """The version of the Cratekit copy in use, the one the agents are measured against."""
    return cratekit.__version__


def crate_version(crate: str) -> tuple[str | None, str | None]:
    """What ``crate --version`` prints for an agent's ``crate``, else why it cannot say.

    ``--version`` exits inside the parser before any verb runs, so nothing is
    read from the network or the keychain and nothing is written. It runs in a
    session of its own with stdin closed and only ``PATH`` set, and one past
    :data:`VERSION_TIMEOUT` is killed with its whole group and its pipe closed,
    so a hung script, or a child it left holding the pipe, reads as cannot
    report and never stalls the report.
    """
    import selectors  # noqa: PLC0415 - the one other seam that starts a process
    import signal  # noqa: PLC0415 - see above
    import subprocess  # noqa: PLC0415 - see above

    if not crate_runs(crate):
        return None, f"{crate} is not an executable file"
    try:
        child = subprocess.Popen(  # noqa: S603 - the agent's own absolute crate, one fixed flag
            [crate, "--version"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env={"PATH": os.pathsep.join(SYSTEM_PATH)},
            start_new_session=True,
        )
    except OSError as exc:
        return None, f"{crate} could not be started ({exc.strerror or exc})"
    assert child.stdout is not None
    deadline = time.monotonic() + VERSION_TIMEOUT
    out, ended = b"", False
    # Read in chunks, keeping at most VERSION_READ_LIMIT bytes, until the pipe
    # closes or the time runs out, so a flood costs no memory and a hang no time.
    with selectors.DefaultSelector() as ready:
        ready.register(child.stdout, selectors.EVENT_READ)
        while (left := deadline - time.monotonic()) > 0:
            if not ready.select(left):
                continue
            chunk = os.read(child.stdout.fileno(), 4096)
            if not chunk:
                ended = True
                break
            out = (out + chunk)[:VERSION_READ_LIMIT]
    try:
        if not ended:
            raise subprocess.TimeoutExpired([crate, "--version"], VERSION_TIMEOUT)
        child.wait(timeout=max(deadline - time.monotonic(), 0.01))
    except subprocess.TimeoutExpired:
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except OSError:
            child.kill()
        child.stdout.close()
        try:
            child.wait(timeout=VERSION_TIMEOUT)
        except subprocess.TimeoutExpired:
            pass
        return None, f"{crate} --version did not answer within {VERSION_TIMEOUT:g} seconds"
    child.stdout.close()
    if child.returncode != 0:
        return None, f"{crate} --version exited {child.returncode}"
    words = out.decode(errors="replace").strip()
    line = words.splitlines()[0].strip() if words else ""
    if not line:
        return None, f"{crate} --version printed nothing"
    return line, None


def _version_key(text: str) -> tuple[int, ...] | None:
    """``X.Y.Z`` as numbers with trailing zeros dropped, so 0.23 equals 0.23.0; else None."""
    parts = text.split(".")
    if not all(part.isascii() and part.isdigit() for part in parts):
        return None
    numbers = [int(part) for part in parts]
    while len(numbers) > 1 and numbers[-1] == 0:
        numbers.pop()
    return tuple(numbers)


@dataclass(frozen=True, slots=True)
class AgentVersion:
    """One agent's version beside the running copy's: ``warn`` or ``info``, and the words."""

    key: str
    crate: str | None
    reported: str | None
    running: str
    status: str
    words: str

    def summary(self) -> dict[str, Any]:
        return {
            "crate": self.crate,
            "reported": self.reported,
            "running": self.running,
            "status": self.status,
            "detail": self.words,
        }


def _level_words(crate: str | None) -> str:
    named = f"the copy at {crate}" if crate else "the copy the agent names"
    return (
        "run crate schedule install again from the copy the night should run, "
        f"or upgrade {named}"
    )


def agent_version(key: str, who: str, crate: str | None, why: str | None = None) -> AgentVersion:
    """``who``'s version, read by running ``crate``; ``why`` is a reason it is unknown already.

    Older than the running copy, or not readable at all, is ``warn`` with how
    to bring the night level; equal or newer is ``info``.
    """
    running = running_version()
    reported = None
    if why is None and crate is None:
        why = "its agent names no crate"
    if why is None and crate is not None:
        reported, why = crate_version(crate)

    def answer(status: str, words: str) -> AgentVersion:
        return AgentVersion(key, crate, reported, running, status, words)

    if reported is None:
        return answer(
            WARN,
            f"{who}'s crate cannot report its version ({why}), so whether it is older "
            f"than this copy's {running} is unknown; {_level_words(crate)}",
        )
    theirs, ours = _version_key(reported), _version_key(running)
    if theirs is None or ours is None:
        return answer(
            WARN,
            f"{who}'s crate reports {reported!r}, which is not X.Y.Z, so whether it is "
            f"older than this copy's {running} is unknown; {_level_words(crate)}",
        )
    if theirs < ours:
        return answer(
            WARN,
            f"{who} runs Cratekit {reported} from {crate}, older than this copy's "
            f"{running}; {_level_words(crate)}",
        )
    if theirs == ours:
        return answer(INFO, f"{who} runs Cratekit {reported} from {crate}, the same as this copy")
    return answer(
        INFO, f"{who} runs Cratekit {reported} from {crate}, newer than this copy's {running}"
    )


def read_retry_crate(path: Path | None = None) -> str | None:
    """The ``crate`` the retry agent runs, None when none is installed, ``ValueError`` when unreadable."""
    target = path if path is not None else retry_plist_path()
    document = _load_plist(target, RETRY_LABEL, "the night's retry agent")
    if document is None:
        return None
    raw = document.get("ProgramArguments")
    if not (isinstance(raw, list) and raw and isinstance(raw[0], str) and raw[0]):
        raise ValueError(f"{target} names no crate")
    return raw[0]


def agent_versions(found: Installed | None, unreadable: str | None) -> list[AgentVersion]:
    """The night agent's version and the retry agent's, each only where one is installed.

    An agent whose plist cannot be read is a version that cannot be read, so
    ``warn``, never left out.
    """
    versions: list[AgentVersion] = []
    if unreadable is not None:
        versions.append(
            agent_version(NIGHT_VERSION_KEY, "the night", None, "its agent cannot be read")
        )
    elif found is not None:
        versions.append(agent_version(NIGHT_VERSION_KEY, "the night", found.crate))
    try:
        retry = read_retry_crate()
    except ValueError as exc:
        versions.append(agent_version(RETRY_VERSION_KEY, "the night's retry", None, str(exc)))
    else:
        if retry is not None:
            versions.append(agent_version(RETRY_VERSION_KEY, "the night's retry", retry))
    return versions


def _clock_words(at: tuple[int, int] | None) -> str:
    return "no time" if at is None else f"{at[0]:02d}:{at[1]:02d}"


def next_run(at: tuple[int, int], moment: datetime) -> datetime:
    """The first firing at ``at`` after ``moment``, in ``moment``'s own zone (U1074)."""
    first = moment.replace(hour=at[0], minute=at[1], second=0, microsecond=0)
    return first if first > moment else first + timedelta(days=1)


def _next(found: Installed | None, unreadable: str | None, state: str, moment: datetime) -> tuple[str, datetime | None]:
    """When the agent next runs, in words, and the instant when one is coming.

    Only an agent install wrote and launchd holds runs; every other state says
    why none is coming, never a time.
    """
    if unreadable is not None or (found is not None and not found.runs_the_night):
        return "not the night pass's agent", None
    if state == UNKNOWN:
        return "unknown", None
    if found is None:
        return ("unknown", None) if state == LOADED else ("off", None)
    if state != LOADED or found.at is None:
        return "not loaded", None
    when = next_run(found.at, moment)
    day = "today" if when.date() == moment.date() else "tomorrow"
    return f"{day} at {_clock_words(found.at)}", when


# ---------------------------------------------------------------------------
# The arguments
# ---------------------------------------------------------------------------


def _at(text: str) -> tuple[int, int]:
    """``HH:MM``, a time of day on the 24 hour clock."""
    hour_text, sep, minute_text = text.partition(":")
    if (
        sep
        and len(hour_text) in (1, 2)
        and len(minute_text) == 2
        and hour_text.isdigit()
        and minute_text.isdigit()
    ):
        hour, minute = int(hour_text), int(minute_text)
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return hour, minute
    raise argparse.ArgumentTypeError(
        f"must be a time of day as HH:MM on the 24 hour clock, found {text!r}"
    )


def build_install(parser: argparse.ArgumentParser, entry: registry.Entry) -> None:
    del entry
    parser.add_argument(
        "--at",
        type=_at,
        default=DEFAULT_AT,
        metavar="HH:MM",
        help=(
            "when the night pass runs each day, any hour, local time on the 24 hour clock "
            f"(default {_clock_words(DEFAULT_AT)})"
        ),
    )
    parser.set_defaults(_handler=install)


def _swipe_serve_flag(parser: argparse.ArgumentParser, verb: str) -> None:
    parser.add_argument(
        "--swipe-serve", action="store_true",
        help=f"{verb} the swipe service's login item instead of the night's, which works "
        "with the swipe module switched off",
    )


def build_show(parser: argparse.ArgumentParser, entry: registry.Entry) -> None:
    del entry
    _swipe_serve_flag(parser, "show")
    parser.set_defaults(_handler=show)


def build_remove(parser: argparse.ArgumentParser, entry: registry.Entry) -> None:
    del entry
    _swipe_serve_flag(parser, "remove")
    parser.set_defaults(_handler=remove)


# ---------------------------------------------------------------------------
# The verbs
# ---------------------------------------------------------------------------


def _macos_only(verb: str) -> None:
    running = platform()
    if running != MACOS:
        raise refuse(
            "schedule-platform-unsupported",
            f"crate schedule {verb} needs launchd, which is macOS's; this is "
            f"{running}, so there is no schedule to {verb} here",
            steps=("run crate sync night from this platform's own scheduler, or by hand",),
            origin=_ORIGIN,
            detail={"platform": running},
        )


def _as_the_person(verb: str) -> None:
    """Refuse root, whose ``gui/0`` is nobody's login."""
    if uid() == 0:
        raise refuse(
            "refused-by-policy",
            f"crate schedule {verb} runs as you, never as root, so the agent is "
            "yours and loads with your login",
            steps=(f"run crate schedule {verb} again as yourself, not as root",),
            origin=_ORIGIN,
            detail={"uid": 0},
        )


def _launchctl_failed(what: str, answer: Answer | None, **detail: Any) -> Exception:
    if answer is None:
        said = "launchd still holds the agent after launchctl answered its bootout"
        answer = Answer(code=0, words="")
    else:
        said = f"launchctl answered {answer.code}, {answer.words or 'nothing'}"
    return refuse(
        "schedule-launchctl-failed",
        f"{what}: {said}",
        steps=("read crate schedule show, then run the verb again",),
        origin=_ORIGIN,
        detail={"launchctl_code": answer.code, "launchctl_words": answer.words, **detail},
    )


def _row(key: str, title: str, detail: str, status: str = "info") -> dict[str, Any]:
    return {"key": key, "title": title, "status": status, "detail": detail, "remedy": None}


def _boot_out(what: str, label: str = LABEL) -> bool:
    """Boot the agent ``label`` out if launchd may hold it. True when one was booted out.

    Only launchd's not loaded answer afterwards lets a caller go on.
    """
    state, _answer = loaded(label)
    if state == NOT_LOADED:
        return False
    out = launchctl("bootout", _service(label))
    after, check = settled(label)
    if after != NOT_LOADED:
        if not out.ok:
            said: Answer | None = out
        elif after == LOADED:
            said = None
        else:
            said = check
        raise _launchctl_failed(what, said, state=after)
    # One was booted out only when launchd held it or the bootout took.
    return state == LOADED or out.ok


def _remove_plist(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError as exc:
        raise refuse(
            "schedule-agent-unwritten",
            f"the agent's plist {path} could not be removed ({exc})",
            remedy=Remedy.GRANT_PATH_ACCESS,
            origin=_ORIGIN,
            detail={"plist": str(path)},
        ) from None


def _install(crate: Path, at: tuple[int, int]) -> tuple[Path, Path, dict[str, str], bool]:
    """The install under the staging lock: boot out, write, bootstrap, read back."""
    target = plist_path()
    log = log_path()
    had_plist = target.exists()
    booted = _boot_out("the schedule already installed could not be booted out")
    replaced = booted or had_plist
    env = environment(crate)
    payload = plistlib.dumps(agent(crate, at, log, env), sort_keys=True)
    try:
        config.mkdir_private(log.parent)
        config.mkdir_mounted(target.parent)
        config.atomic_write_bytes(payload, target, mode=PLIST_MODE)
    except OSError as exc:
        # Say that the earlier agent is booted out by now, its plist unchanged.
        earlier = (
            "; the schedule installed before is booted out and its plist kept, so it is "
            "off until the next login or an install that succeeds"
            if booted
            else ""
        )
        raise refuse(
            "schedule-agent-unwritten",
            f"the night pass's agent could not be written to {target} ({exc}){earlier}",
            remedy=Remedy.GRANT_PATH_ACCESS,
            origin=_ORIGIN,
            detail={"plist": str(target), "log": str(log), "booted_out": booted},
        ) from None
    answer = launchctl("bootstrap", _domain(), str(target))
    state, check = loaded() if answer.ok else (UNKNOWN, answer)
    if state != LOADED:
        # Nothing half installed: boot out again, and remove the plist only once
        # launchd reads it absent, so show and remove still find what it holds.
        launchctl("bootout", _service())
        after, _after_answer = settled()
        failed = answer if not answer.ok else check
        if after != NOT_LOADED:
            raise _launchctl_failed(
                "the night pass's agent could not be loaded, and launchd may still hold "
                "it, so its plist is kept; crate schedule remove takes it away",
                failed,
                plist=str(target),
                replaced=replaced,
                state=after,
            )
        _remove_plist(target)
        earlier = "; the schedule installed before it was removed too" if replaced else ""
        raise _launchctl_failed(
            f"the night pass's agent could not be loaded, so nothing is installed{earlier}",
            failed,
            plist=str(target),
            replaced=replaced,
        )
    return target, log, env, replaced


def _retry_refused(message: str, **detail: Any) -> Exception:
    return refuse(
        "schedule-agent-unwritten",
        message,
        steps=("nothing to do; the next scheduled run goes ahead as usual",),
        origin=_ORIGIN,
        detail=detail,
    )


def install_retry(at: Sequence[datetime], *, run_id: str) -> Path:
    """Write and load the retry agent at slots ``at`` for a night refused so (U1140).

    Only on macOS, never as root, and only beside the night's own agent as
    install writes it, whose crate, log and environment it carries, so a retry
    reads the installation the night does. Under the staging lock, as install's
    bootout is, so no retry in progress is ended by its replacement. Refuses
    with nothing left loaded when it cannot.
    """
    if platform() != MACOS:
        raise _retry_refused(f"launchd is macOS's and this is {platform()}")
    if uid() == 0:
        raise _retry_refused("a retry is never written for root")
    try:
        found = read_agent()
    except ValueError as exc:
        raise _retry_refused(f"the night's agent cannot be read ({exc})") from None
    if found is None:
        raise _retry_refused("the night's agent is not installed, so nothing schedules the night")
    if not found.runs_the_night or found.crate is None or found.log is None:
        raise _retry_refused("the night's agent is not the one crate schedule install writes")
    target = retry_plist_path()
    payload = plistlib.dumps(
        retry_agent(found.crate, at, found.log, found.environment), sort_keys=True
    )
    with staging_lock.held("crate sync night", run_id=run_id):
        _boot_out("the earlier retry could not be booted out", RETRY_LABEL)
        try:
            config.mkdir_mounted(target.parent)
            config.atomic_write_bytes(payload, target, mode=PLIST_MODE)
        except OSError as exc:
            raise _retry_refused(
                f"the retry agent could not be written to {target} ({exc})", plist=str(target)
            ) from None
        answer = launchctl("bootstrap", _domain(), str(target))
        state, check = loaded(RETRY_LABEL) if answer.ok else (UNKNOWN, answer)
        if state != LOADED:
            launchctl("bootout", _service(RETRY_LABEL))
            after, _after_answer = settled(RETRY_LABEL)
            if after == NOT_LOADED:
                _remove_plist(target)
            raise _launchctl_failed(
                "the retry agent could not be loaded", answer if not answer.ok else check,
                plist=str(target), state=after,
            )
    return target


def clear_retry() -> bool:
    """Boot out the retry agent and delete its plist, when there is one. True when one was.

    The caller holds the staging lock. Read only by its plist, so a Mac with
    no retry written is never asked about one.
    """
    if platform() != MACOS or uid() == 0:
        return False
    target = retry_plist_path()
    if not target.exists():
        return False
    _boot_out("the night's retry could not be booted out, so its plist is kept", RETRY_LABEL)
    _remove_plist(target)
    return True


def install(ctx: Context) -> Envelope:
    """Write the night pass's agent and load it. See the module docstring."""
    _macos_only("install")
    _as_the_person("install")
    at: tuple[int, int] = ctx.args.at
    crate = _resolved_crate()
    with staging_lock.held("crate schedule install", run_id=ctx.run.run_id):
        target, log, env, replaced = _install(crate, at)
    when = _clock_words(at)
    rows = [
        _row("schedule.agent", "agent", f"{target}, loaded into {_domain()}", "ok"),
        _row("schedule.at", "runs at", f"{when} each day, local time"),
        _row("schedule.crate", "runs", " ".join([str(crate), *NIGHT_ARGV])),
        _row("schedule.log", "log", str(log)),
    ]
    if replaced:
        rows.append(_row("schedule.replaced", "replaced", "the schedule installed before was replaced"))
    return ctx.envelope(
        data={
            "checks": rows,
            "summary": {
                "schedule": {
                    "label": LABEL,
                    "plist": str(target),
                    "at": when,
                    "crate": str(crate),
                    "argv": [str(crate), *NIGHT_ARGV],
                    "log": str(log),
                    "environment": dict(env),
                    "loaded": True,
                    "replaced": replaced,
                }
            },
        },
        outcome=Outcome.OK,
    )


def _agents_file(found: Installed | None, key: str) -> Path | None:
    """The state entry ``key`` where the installed agent keeps it, None for this copy's own."""
    if found is None or not found.environment.get(config.ENV_STATE_DIR):
        return None
    return Path(found.environment[config.ENV_STATE_DIR]) / config.state_file(key).relative


def _nights_record(found: Installed | None) -> dict[str, Any] | None:
    """The last night's record as things stand now, from the state the agent carries."""
    return sync_night.settle(
        sync_night.read_status(_agents_file(found, sync_night.STATUS_KEY)),
        lock=_agents_file(found, staging_lock.STATE_KEY),
    )


def _last_firing(record: Mapping[str, Any] | None) -> list[datetime]:
    """Every time the record gives for a firing, one refused over an owed pass included."""
    if not record:
        return []
    firing = record.get("firing")
    said = [record.get("started"), record.get("ended")]
    said.append(firing.get("ended") if isinstance(firing, dict) else None)
    times: list[datetime] = []
    for one in said:
        try:
            moment = datetime.fromisoformat(str(one))
        except ValueError:
            continue
        times.append(moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc))
    return times


#: How long past its hour a night that has not fired is worth a word (U1226).
LATE = timedelta(days=1)


def night_trouble() -> str | None:
    """Why the night needs looking at, or None: it never ended, or it is late (U1226).

    None unless the night is on, an agent with an hour installed and loaded, and
    while its pass runs; an agent that cannot run the night is late too, once
    it has not. Late is more than :data:`LATE` past the first hour that came
    after the last firing or, when that is later, after the agent was installed, so
    turning the night on again says nothing at once. A record that cannot be
    read says so on doctor's own row, and is no lateness.
    """
    try:
        found = read_agent()
        if found is None or found.at is None:
            return None
        state, _answer = loaded()
        if state == NOT_LOADED:
            return None
        if state != LOADED:
            return "whether the night is on could not be read from launchd"
        installed = datetime.fromtimestamp(plist_path().stat().st_mtime, tz=timezone.utc)
        record = _nights_record(found)
    except (OSError, ValueError):
        return None
    if record is not None and record.get("outcome") == sync_night.STARTED:
        if record.get(sync_night.RUNNING_KEY) is not False:
            return None
        return "the last night started and never ended"
    fired = _last_firing(record)
    last = max([installed, *fired]).astimezone()
    due = next_run(found.at, last)
    if now() - due <= LATE:
        return None
    since = f"since {max(fired).astimezone():%Y-%m-%d %H:%M}" if fired else "since it was installed"
    return (
        f"the night is on and has not run {since}, though it was due at "
        f"{due:%Y-%m-%d %H:%M}; crate schedule show says how it stands"
    )


def _night_line(found: Installed | None) -> tuple[str, str]:
    """The last night's line, read from the state the installed agent carries."""
    try:
        record = _nights_record(found)
    except ValueError as exc:
        return f"the night pass's record cannot be read: {exc}", "warn"
    if record is None:
        return "no night pass has run on this installation", "info"
    return str(record["line"]), "info"


def _retry_line(found: Installed | None) -> tuple[str | None, str]:
    """A retry still to come (U1140), read from the state the agent carries, or None."""
    try:
        state = night_retry.read(_agents_file(found, night_retry.STATE_KEY))
    except ValueError as exc:
        return f"the night's retry cannot be read: {exc}", "warn"
    words = night_retry.pending_words(state, now())
    if words is None:
        return None, "info"
    if not retry_plist_path().exists():
        return f"{words} was kept, but no retry agent is installed to run it", "warn"
    return f"pending: {words}", "info"


def show(ctx: Context) -> Envelope:
    """Read the schedule back, and write nothing. See the module docstring."""
    if ctx.args.swipe_serve:
        from cratekit.cli import swipe_login  # noqa: PLC0415 - it imports this module

        return swipe_login.installed(ctx)
    _macos_only("show")
    _as_the_person("show")
    target = plist_path()
    rows: list[dict[str, Any]] = []
    try:
        found = read_agent(target)
        unreadable = None
    except ValueError as exc:
        found, unreadable = None, str(exc)
    state, answer = loaded()
    problems: list[str] = []
    if unreadable is not None:
        problems.append(unreadable)
        rows.append(_row("schedule.agent", "agent", f"the plist cannot be read: {unreadable}", "fail"))
    elif found is None:
        rows.append(_row("schedule.agent", "agent", f"not installed, no plist at {target}"))
    else:
        rows.append(_row("schedule.agent", "agent", f"installed at {target}", "ok"))
        rows.append(_row("schedule.at", "runs at", f"{_clock_words(found.at)} each day, local time"))
        rows.append(
            _row(
                "schedule.crate",
                "runs",
                " ".join(found.program) or "nothing",
                "info" if found.runs_the_night else "fail",
            )
        )
        for problem in found.problems:
            problems.append(problem)
            rows.append(_row("schedule.problem", "not the night's agent", problem, "fail"))
        if found.log:
            rows.append(_row("schedule.log", "log", found.log))
    versions = agent_versions(found, unreadable)
    for version in versions:
        title = "night version" if version.key == NIGHT_VERSION_KEY else "retry version"
        rows.append(_row(version.key, title, version.words, version.status))
    if state == LOADED:
        loaded_words, loaded_status = f"loaded into {_domain()}", "ok"
        if found is None and unreadable is None:
            # Launchd holds an agent no plist describes, so the report is not clean.
            problem = f"launchd holds {LABEL} but no plist is at {target}; crate schedule remove unloads it"
            problems.append(problem)
            loaded_words, loaded_status = problem, "fail"
    elif state == NOT_LOADED:
        loaded_words, loaded_status = "not loaded", "warn" if found else "info"
    else:
        loaded_words = f"launchd could not be read ({answer.code}, {answer.words or 'nothing said'})"
        loaded_status = "warn"
    rows.append(_row("schedule.loaded", "launchd", loaded_words, loaded_status))
    next_words, coming = _next(found, unreadable, state, now())
    rows.append(_row("schedule.next", "next run", next_words))
    line, line_status = _night_line(found)
    rows.append(_row("schedule.last", "last run", line, line_status))
    retry, retry_status = _retry_line(found)
    rows.append(_row("schedule.retry", "retry", retry or "none pending", retry_status))
    data = {
        "checks": rows,
        "summary": {
            "schedule": {
                "label": LABEL,
                "plist": str(target),
                "installed": found is not None,
                "unreadable": unreadable,
                "at": None if found is None or found.at is None else _clock_words(found.at),
                "crate": None if found is None else found.crate,
                "argv": [] if found is None else list(found.program),
                "runs_the_night": None if found is None else found.runs_the_night,
                "problems": problems,
                # Never a value this build would not carry; problems name it.
                "environment": {} if found is None else {
                    name: value for name, value in found.environment.items()
                    if name in allowed_names()
                },
                "loaded": state,
                "last": line,
                "retry": retry,
                # Each agent's Cratekit beside this copy's, or None (U1157).
                **{
                    name: next((v.summary() for v in versions if v.key == key), None)
                    for name, key in (
                        ("night_version", NIGHT_VERSION_KEY),
                        ("retry_version", RETRY_VERSION_KEY),
                    )
                },
                "next": next_words,
                "next_run": None if coming is None else coming.isoformat(timespec="minutes"),
            }
        },
    }
    if not problems:
        return ctx.envelope(data=data, outcome=Outcome.NO_OP)
    # An unreadable or foreign agent fails, with the rows saying what was read.
    cause = refuse(
        "schedule-agent-unusable",
        "; ".join(problems),
        steps=("run crate schedule install to replace it, or crate schedule remove",),
        origin=_ORIGIN,
        detail={"plist": str(target), "problems": problems},
    ).cause
    return output.build(
        verb=ctx.entry.name,
        run_id=ctx.run.run_id,
        schema=ctx.entry.output_schema or output.current_schema("diagnostic"),
        started=ctx.started,
        outcome=Outcome.FAILED,
        code=cause.code,
        data=data,
        cause=cause,
    )


def remove(ctx: Context) -> Envelope:
    """Boot the agent out and delete its plist. See the module docstring."""
    if ctx.args.swipe_serve:
        from cratekit.cli import swipe_login  # noqa: PLC0415 - it imports this module

        return swipe_login.uninstall(ctx)
    _macos_only("remove")
    _as_the_person("remove")
    target = plist_path()
    with staging_lock.held("crate schedule remove", run_id=ctx.run.run_id):
        had_plist = target.exists()
        booted = _boot_out("the schedule could not be booted out, so its plist is kept")
        if had_plist:
            _remove_plist(target)
        retried = clear_retry()
        # A retry kept with no agent to run it is no longer to come (U1140).
        night_retry.supersede()
    if not (booted or had_plist or retried):
        return ctx.envelope(
            data={
                "checks": [_row("schedule.agent", "agent", "nothing installed, nothing removed")],
                "summary": {"schedule": {"label": LABEL, "plist": str(target), "removed": False}},
            },
            outcome=Outcome.NO_OP,
        )
    rows = [_row("schedule.agent", "agent", f"removed {target}" if had_plist else "no plist was there", "ok")]
    rows.append(_row("schedule.loaded", "launchd", "booted out" if booted else "was not loaded"))
    if retried:
        rows.append(_row("schedule.retry", "retry", f"booted out and removed {retry_plist_path()}"))
    return ctx.envelope(
        data={
            "checks": rows,
            "summary": {
                "schedule": {
                    "label": LABEL,
                    "plist": str(target),
                    "removed": True,
                    "booted_out": booted,
                    "deleted": had_plist,
                    "retry_removed": retried,
                }
            },
        },
        outcome=Outcome.OK,
    )


__all__: Sequence[str] = (
    "NIGHT_VERSION_KEY",
    "RETRY_VERSION_KEY",
    "VERSION_TIMEOUT",
    "AgentVersion",
    "agent_version",
    "agent_versions",
    "crate_version",
    "read_retry_crate",
    "running_version",
    "Answer",
    "DEFAULT_AT",
    "LABEL",
    "NIGHT_ARGV",
    "PLIST_KEYS",
    "RETRY_ARGV",
    "RETRY_LABEL",
    "agent",
    "build_install",
    "build_remove",
    "allowed_names",
    "binary_names",
    "build_show",
    "clear_retry",
    "carried_names",
    "crate_runs",
    "crate_path",
    "environment",
    "install",
    "install_retry",
    "launch_agents_dir",
    "launchctl",
    "loaded",
    "next_run",
    "now",
    "override_names",
    "platform",
    "plist_path",
    "read_agent",
    "remove",
    "resolved_names",
    "retry_agent",
    "retry_plist_path",
    "show",
)
