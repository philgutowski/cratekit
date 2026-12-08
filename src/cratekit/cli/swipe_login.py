"""``crate swipe serve --install``, ``--uninstall`` and ``--installed`` (U1008).

A login item keeps the swipe service running, so the phone always finds the
Mac: ``--install`` writes one launchd agent of the person's own that runs the
absolute ``crate swipe serve --port N`` at login and again whenever it exits,
and bootstraps it into ``gui/<uid>``; ``--uninstall`` boots it out and deletes
its plist; ``--installed`` reads the plist, launchd, the port, the Mac's
Tailscale address and the service's Trash refusals (U1036) back and writes nothing.
``--apply-waiting`` runs the waiting answers' unattended apply once and exits (U1012,
:func:`swipe_serve.apply_waiting`). With none of them, ``crate swipe serve`` serves in
the terminal as it always did (:mod:`cratekit.cli.swipe_serve`).

The plist lives in the person's LaunchAgents, never in the repository, and
carries the night schedule's environment (:func:`schedule.environment`):
absolute directories and binary overrides, never a credential. Its output is
appended to the ``swipe_serve_log`` state entry. Every process this module
starts goes through :func:`schedule.launchctl` or :func:`tailscale_status`,
each replaced in every test, and the loopback probe through :func:`probe`.

It sits under ``cli`` because it reuses the schedule's launchd seams, which the
swipe module's layer may not import.
"""

from __future__ import annotations

import argparse
import http.client
import plistlib
from pathlib import Path
from typing import TYPE_CHECKING, Any

from cratekit.cli import schedule, swipe_serve
from cratekit.cli.output import Envelope
from cratekit.core import config
from cratekit.core.cause import Outcome, refuse
from cratekit.core.exit_codes import Remedy

#: The swipe service's port and address, as :mod:`cratekit.swipe.service` names
#: them; the swipe module is imported only by the verb that serves, so the
#: package's seam is crossed inside a function (tests pin the two equal).
DEFAULT_PORT = 8473
LOOPBACK = "127.0.0.1"

if TYPE_CHECKING:  # pragma: no cover - import cycle avoidance for typing only
    from cratekit.cli import Context

_ORIGIN = ("swipe", "serve")

#: The agent's launchd label, and the plist's file name.
LABEL = "cratekit.swipe-serve"
PLIST_NAME = f"{LABEL}.plist"

#: The words the agent runs after the absolute ``crate``, then the port.
SERVE_ARGV: tuple[str, ...] = ("swipe", "serve", "--port")

#: The declared state entry the agent's output is appended to.
LOG_KEY = "swipe_serve_log"

#: How long the loopback probe waits for the service to answer, in seconds.
PROBE_TIMEOUT = 2.0

#: Every key the agent's plist holds, and nothing else.
PLIST_KEYS: frozenset[str] = frozenset(
    {
        "Label",
        "ProgramArguments",
        "KeepAlive",
        "RunAtLoad",
        "StandardOutPath",
        "StandardErrorPath",
        "EnvironmentVariables",
    }
)

#: Where ``tailscale`` is looked for after ``PATH``: the Mac app's own command
#: line tool, then Homebrew's two prefixes (U1011).
TAILSCALE_PATHS: tuple[str, ...] = (
    "/Applications/Tailscale.app/Contents/MacOS/Tailscale",
    "/opt/homebrew/bin/tailscale",
    "/usr/local/bin/tailscale",
)

#: How long ``tailscale status`` may take, in seconds.
TAILSCALE_TIMEOUT = 5.0

#: The setting Tailscale documents for running the Mac app's own binary as its
#: command line tool from a process with no terminal, such as the menu bar app;
#: without it that binary raises Tailscale's window and times out (U1039). A
#: ``tailscale`` that is only the command line tool ignores it.
TAILSCALE_CLI_ENV: dict[str, str] = {"TAILSCALE_BE_CLI": "1"}

#: The three answers ``--installed`` gives for the probe.
ANSWERING = "answering"
SILENT = "not answering"


def plist_path() -> Path:
    return schedule.launch_agents_dir() / PLIST_NAME


def log_path() -> Path:
    return schedule._absolute(config.state_path(LOG_KEY))


def probe(port: int) -> bool:
    """Whether the swipe service answers its page on the loopback ``port``."""
    connection = http.client.HTTPConnection(LOOPBACK, port, timeout=PROBE_TIMEOUT)
    try:
        connection.request("GET", "/")
        return connection.getresponse().status == 200
    except (OSError, http.client.HTTPException):
        return False
    finally:
        connection.close()


def tailscale_status() -> tuple[Any, str]:
    """``tailscale status --json`` read once, or None and why not.

    The one place this module starts ``tailscale``, replaced in every test. It
    asks the local daemon only, and a missing, failing or slow command is said,
    never raised. It runs with :data:`TAILSCALE_CLI_ENV`, so the Mac app's
    binary acts as the command line tool even with no terminal.
    """
    import json  # noqa: PLC0415 - confined to the one seam
    import os  # noqa: PLC0415
    import shutil  # noqa: PLC0415
    import subprocess  # noqa: PLC0415

    found = shutil.which("tailscale") or next(
        (one for one in TAILSCALE_PATHS if Path(one).is_file()), None)
    if found is None:
        return None, "tailscale is not installed"
    try:
        done = subprocess.run(  # noqa: S603 - a found binary and fixed words
            [found, "status", "--json"], capture_output=True, text=True,
            env={**os.environ, **TAILSCALE_CLI_ENV},
            timeout=TAILSCALE_TIMEOUT, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        return None, f"tailscale could not be run ({exc})"
    if done.returncode != 0:
        said = done.stderr.strip() or done.stdout.strip() or "nothing"
        return None, f"tailscale status answered {done.returncode}, {said}"
    try:
        return json.loads(done.stdout), ""
    except ValueError:
        return None, "tailscale status printed no JSON"


def tailscale_address() -> dict[str, str | None]:
    """The HTTPS address Tailscale gives this Mac, its MagicDNS name, or None
    with why: a phone reaches the service's front there."""
    document, why = tailscale_status()
    if document is None:
        return {"address": None, "said": why}
    if not isinstance(document, dict):
        return {"address": None, "said": "tailscale status printed no status"}
    state = document.get("BackendState")
    if state != "Running":
        return {"address": None, "said": f"tailscale is not running ({state or 'no state'})"}
    own = document.get("Self")
    name = own.get("DNSName") if isinstance(own, dict) else None
    if not isinstance(name, str) or not name.strip(". "):
        return {"address": None, "said": "tailscale gives this Mac no MagicDNS name"}
    return {"address": f"https://{name.strip().rstrip('.')}", "said": ""}


def agent(crate: Path, port: int, log: Path, env: dict[str, str]) -> dict[str, Any]:
    """The agent's plist, as a mapping. Frozen: these keys, and these only."""
    return {
        "Label": LABEL,
        "ProgramArguments": [str(crate), *SERVE_ARGV, str(port)],
        "KeepAlive": True,
        "RunAtLoad": True,
        "StandardOutPath": str(log),
        "StandardErrorPath": str(log),
        "EnvironmentVariables": dict(env),
    }


# ---------------------------------------------------------------------------
# The verb's arguments
# ---------------------------------------------------------------------------


def build_serve(parser: argparse.ArgumentParser, entry: Any) -> None:
    """Declare ``swipe serve`` and its login item flags, one at a time."""
    swipe_serve.build_serve(parser, entry)
    chosen = parser.add_mutually_exclusive_group()
    chosen.add_argument(
        "--install", action="store_true",
        help="install a launchd login item on macOS that keeps crate swipe serve running on "
        "--port, restarting it whenever it exits; installing it again from the same "
        "environment on the same port changes nothing",
    )
    chosen.add_argument(
        "--uninstall", action="store_true",
        help="unload the login item and delete it; nothing installed is a no op",
    )
    chosen.add_argument(
        "--installed", action="store_true",
        help="show whether the login item is installed, loaded and answering, the "
        "Mac's Tailscale address, and whether the service's runs were refused by the "
        "library volume's Trash, writing nothing",
    )
    chosen.add_argument(
        "--apply-waiting", action="store_true",
        help="run the waiting answers' unattended apply once, as a phone's sync starts one "
        "when swipe.auto_apply is on, keep it where the phone's status reads it, and exit; "
        "with the setting off it runs nothing. The menu bar app runs it when rekordbox quits",
    )
    chosen.add_argument(
        "--review-waiting", action="store_true",
        help="bring the waiting answers' apply, every kind, to its gate, rehearsed on a copy, "
        "and print its run for the menu bar app's gate window to open; nothing is applied "
        "until a person answers that gate",
    )
    parser.set_defaults(_handler=serve)


def serve(ctx: Context) -> Envelope:
    """The login item's three verbs, one unattended apply, else serve in the terminal until stopped."""
    if ctx.args.apply_waiting:
        return swipe_serve.apply_waiting(ctx)
    if ctx.args.review_waiting:
        return swipe_serve.review_waiting(ctx)
    if ctx.args.install:
        return install(ctx)
    if ctx.args.uninstall:
        return uninstall(ctx)
    if ctx.args.installed:
        return installed(ctx)
    return swipe_serve.serve(ctx)


# ---------------------------------------------------------------------------
# The refusals
# ---------------------------------------------------------------------------


def _flag(ctx: Context) -> str:
    """How the person asked, for the refusal's words: a swipe flag or the core verb."""
    for name in ("install", "uninstall", "installed"):
        if getattr(ctx.args, name, False):
            return f"swipe serve --{name}"
    return f"schedule {ctx.entry.name.rsplit('.', 1)[-1]} --swipe-serve"


def _launchd_only(ctx: Context) -> None:
    """Refuse a platform without launchd, and root, whose ``gui/0`` is nobody's login."""
    flag = _flag(ctx)
    running = schedule.platform()
    if running != schedule.MACOS:
        raise refuse(
            "swipe-login-item-unsupported",
            f"crate {flag} needs launchd, which is macOS's; this is {running}, "
            "so there is no login item here",
            steps=("run crate swipe serve by hand, or from this platform's own service manager",),
            origin=_ORIGIN,
            detail={"platform": running},
        )
    if schedule.uid() == 0:
        raise refuse(
            "refused-by-policy",
            f"crate {flag} runs as you, never as root, so the login item is yours",
            steps=(f"run crate {flag} again as yourself, not as root",),
            origin=_ORIGIN,
            detail={"uid": 0},
        )


def _launchctl_failed(what: str, answer: schedule.Answer | None) -> Exception:
    if answer is None:
        said = "launchd still holds the login item after launchctl answered its bootout"
        answer = schedule.Answer(code=0, words="")
    else:
        said = f"launchctl answered {answer.code}, {answer.words or 'nothing'}"
    return refuse(
        "swipe-login-item-launchctl-failed",
        f"{what}: {said}",
        steps=("read crate schedule show --swipe-serve, then run the verb again",),
        origin=_ORIGIN,
        detail={"launchctl_code": answer.code, "launchctl_words": answer.words},
    )


def _unwritten(what: str, path: Path, exc: OSError) -> Exception:
    return refuse(
        "swipe-login-item-unwritten",
        f"{what} {path} ({exc})",
        remedy=Remedy.GRANT_PATH_ACCESS,
        origin=_ORIGIN,
        detail={"plist": str(path)},
    )


def _state_read(what: str) -> str:
    """launchd's state for the agent, refusing when it cannot be read."""
    state, answer = schedule.loaded(LABEL)
    if state == schedule.UNKNOWN:
        raise _launchctl_failed(f"{what}, since launchd could not be read", answer)
    return state


def _boot_out(what: str) -> None:
    """Boot the agent out, going on only once launchd reads it absent."""
    out = schedule.launchctl("bootout", schedule._service(LABEL))
    after, check = schedule.settled(LABEL)
    if after != schedule.NOT_LOADED:
        said: schedule.Answer | None = out
        if out.ok:
            said = None if after == schedule.LOADED else check
        raise _launchctl_failed(what, said)


def _unlink(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError as exc:
        raise _unwritten("the login item's plist could not be removed:", path, exc) from None


def _row(key: str, title: str, detail: str, status: str = "info") -> dict[str, Any]:
    return {"key": key, "title": title, "status": status, "detail": detail, "remedy": None}


def _on_disk(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise _unwritten("the login item's plist could not be read:", path, exc) from None


# ---------------------------------------------------------------------------
# The verbs
# ---------------------------------------------------------------------------


def install(ctx: Context) -> Envelope:
    """Write the login item and load it; the same one loaded already is a no op."""
    _launchd_only(ctx)
    port: int = ctx.args.port
    if port == 0:
        raise refuse(
            "swipe-login-item-port-unfixed",
            "a login item needs a fixed port, so the phone's front finds it after every "
            "restart; --port 0 picks a new one each time",
            steps=(f"leave --port out for {DEFAULT_PORT}, or name one from 1 to 65535",),
            origin=_ORIGIN,
            detail={"port": port},
        )
    crate = schedule.crate_path()
    if not schedule.crate_runs(crate):
        raise refuse(
            "swipe-login-item-crate-unresolved",
            f"the crate this install would keep running, {crate}, is not an executable file, "
            "so the login item would run nothing",
            steps=("run crate swipe serve --install from the crate you installed",),
            origin=_ORIGIN,
            detail={"crate": str(crate)},
        )
    target, log = plist_path(), log_path()
    payload = plistlib.dumps(agent(crate, port, log, schedule.environment(crate)), sort_keys=True)
    state = _state_read("the login item could not be installed")
    argv = [str(crate), *SERVE_ARGV, str(port)]
    summary: dict[str, Any] = {"label": LABEL, "plist": str(target), "argv": argv,
                               "log": str(log), "port": port, "loaded": True}
    if state == schedule.LOADED and _on_disk(target) == payload:
        rows = [_row("swipe.login_item", "login item",
                     f"already installed at {target} and loaded, nothing changed", "ok")]
        return ctx.envelope(data={"checks": rows, "summary": {"login_item": {**summary,
                            "changed": False}}}, outcome=Outcome.NO_OP)
    replaced = state == schedule.LOADED
    if replaced:
        _boot_out("the login item already loaded could not be booted out, so its plist is "
                  "unchanged")
    try:
        config.mkdir_private(log.parent)
        config.mkdir_mounted(target.parent)
        config.atomic_write_bytes(payload, target, mode=schedule.PLIST_MODE)
    except OSError as exc:
        raise _unwritten("the login item could not be written to", target, exc) from None
    answer = schedule.launchctl("bootstrap", schedule._domain(), str(target))
    after, check = schedule.loaded(LABEL) if answer.ok else (schedule.UNKNOWN, answer)
    if after != schedule.LOADED:
        failed = answer if not answer.ok else check
        # Nothing half installed: the plist goes only once launchd reads it absent.
        schedule.launchctl("bootout", schedule._service(LABEL))
        if schedule.settled(LABEL)[0] != schedule.NOT_LOADED:
            raise _launchctl_failed(
                "the login item could not be loaded, and launchd may still hold it, so its "
                "plist is kept; crate swipe serve --uninstall takes it away", failed)
        _unlink(target)
        earlier = "; the login item loaded before it is off and removed too" if replaced else ""
        raise _launchctl_failed(
            f"the login item could not be loaded, so nothing is installed{earlier}", failed)
    rows = [
        _row("swipe.login_item", "login item", f"{target}, loaded into {schedule._domain()}", "ok"),
        _row("swipe.runs", "runs", " ".join(argv) + ", at login and whenever it exits"),
        _row("swipe.log", "log", str(log)),
    ]
    if replaced:
        rows.append(_row("swipe.replaced", "replaced", "the login item loaded before was replaced"))
    return ctx.envelope(data={"checks": rows, "summary": {"login_item": {
        **summary, "changed": True, "replaced": replaced}}}, outcome=Outcome.OK)


def uninstall(ctx: Context) -> Envelope:
    """Boot the login item out and delete its plist; nothing there is a no op."""
    _launchd_only(ctx)
    target = plist_path()
    state = _state_read("the login item could not be uninstalled")
    had_plist = target.exists()
    if state == schedule.NOT_LOADED and not had_plist:
        rows = [_row("swipe.login_item", "login item", "nothing installed, nothing removed")]
        return ctx.envelope(data={"checks": rows, "summary": {"login_item": {
            "label": LABEL, "plist": str(target), "removed": False}}}, outcome=Outcome.NO_OP)
    booted = state == schedule.LOADED
    if booted:
        _boot_out("the login item could not be booted out, so its plist is kept")
    _unlink(target)
    rows = [
        _row("swipe.login_item", "login item",
             f"removed {target}" if had_plist else "no plist was there", "ok"),
        _row("swipe.loaded", "launchd", "booted out" if booted else "was not loaded"),
    ]
    return ctx.envelope(data={"checks": rows, "summary": {"login_item": {
        "label": LABEL, "plist": str(target), "removed": True, "booted_out": booted,
        "deleted": had_plist}}}, outcome=Outcome.OK)


def _read(data: bytes) -> tuple[list[str], int | None, list[str]]:
    """The agent's program, port and every way it differs from what this build writes."""
    try:
        document = plistlib.loads(data)
    except Exception:  # noqa: BLE001 - plistlib raises several unrelated types
        return [], None, ["the plist is not a property list"]
    if not isinstance(document, dict):
        return [], None, ["the plist is not a property list"]
    problems: list[str] = []
    if set(document) != PLIST_KEYS or document.get("Label") != LABEL:
        problems.append("its keys differ from the login item this build writes")
    raw = document.get("ProgramArguments")
    program = [str(part) for part in raw] if isinstance(raw, list) else []
    port: int | None = None
    tail = program[1:]
    if len(tail) == len(SERVE_ARGV) + 1 and tuple(tail[:-1]) == SERVE_ARGV and tail[-1].isascii() and tail[-1].isdigit():
        port = int(tail[-1])
    if port is None or not 0 < port <= 65535 or Path(program[0]).name != "crate":
        port = None
        problems.append(f"it runs {' '.join(program) or 'nothing'}, not crate swipe serve on a port")
    elif not schedule.crate_runs(program[0]):
        problems.append(f"the crate it runs, {program[0]}, is not an executable file")
    if document.get("KeepAlive") is not True or document.get("RunAtLoad") is not True:
        problems.append("it is not kept running from login")
    return program, port, problems


#: The wait reason the service's run keeps when a leaving file's Trash refused it
#: (U1036), as :mod:`cratekit.swipe.auto_apply` names it; tests pin the two equal.
TRASH_REASON = "trash-unreachable"


def trash_row() -> dict[str, Any]:
    """Whether the service's own runs were refused by the library volume's Trash (U1036).

    Read off the runs the service kept, never probed here: macOS judges a Trash
    folder by the process asking, so this terminal's answer would say nothing of
    the service's. The latest such refusal warns, with its fix, until a run
    applies after it; it never says ok, since a run that removed nothing never
    asked the Trash.
    """
    from cratekit.swipe import status as swipe_status  # noqa: PLC0415 - the seam, crossed here

    title = "Trash"
    try:
        found = swipe_status.trash_refusal(config.load(), TRASH_REASON)
    except Exception as exc:  # noqa: BLE001 - said, as every other row is
        return _row("swipe.trash", title, f"the service's runs could not be read ({exc})", "warn")
    if found is None:
        return _row("swipe.trash", title, "no run of the service has been refused by the library "
                    "volume's Trash; each run that removes a track asks it first")
    message, at, applied_since = found
    if applied_since:
        return _row("swipe.trash", title, f"refused at {at}, and a run has applied since; the next "
                    "removal asks the Trash again")
    # Said as what that run met, since a Terminal apply since is never kept as a
    # service run: the warning stands until the service itself applies.
    return _row("swipe.trash", title, f"the service's run at {at} could not reach it, and no run "
                f"of the service has applied since (an apply from Terminal is not counted): "
                f"{message}", "warn")


def installed(ctx: Context) -> Envelope:
    """Read the login item, launchd, the port, the Tailscale address and the service's
    Trash refusals back, and write nothing."""
    _launchd_only(ctx)
    target = plist_path()
    data = _on_disk(target)
    program, port, problems = _read(data) if data is not None else ([], None, [])
    state, answer = schedule.loaded(LABEL)
    asked = port if port is not None else getattr(ctx.args, "port", DEFAULT_PORT)
    answering = probe(asked) if asked else False
    rows = []
    if data is None:
        rows.append(_row("swipe.login_item", "login item", f"not installed, no plist at {target}"))
    else:
        rows.append(_row("swipe.login_item", "login item", f"installed at {target}",
                         "warn" if problems else "ok"))
        rows.append(_row("swipe.runs", "runs", " ".join(program) or "nothing"))
        rows.extend(_row("swipe.problem", "not the login item", p, "warn") for p in problems)
    if state == schedule.LOADED:
        words, status = f"loaded into {schedule._domain()}", "ok" if data is not None else "warn"
    elif state == schedule.NOT_LOADED:
        words, status = "not loaded", "warn" if data is not None else "info"
    else:
        words = f"launchd could not be read ({answer.code}, {answer.words or 'nothing said'})"
        status = "warn"
    rows.append(_row("swipe.loaded", "launchd", words, status))
    rows.append(_row("swipe.answering", "port",
                     f"{ANSWERING if answering else SILENT} on {LOOPBACK}:{asked}",
                     "ok" if answering else ("warn" if data is not None else "info")))
    summary = {
        "label": LABEL, "plist": str(target), "installed": data is not None,
        "argv": program, "port": asked, "problems": problems, "loaded": state,
        "answering": answering,
    }
    rows.append(trash_row())
    tailscale = tailscale_address()
    rows.append(_row("swipe.tailscale", "tailscale",
                     tailscale["address"] or f"no address: {tailscale['said']}",
                     "ok" if tailscale["address"] else "warn"))
    return ctx.envelope(data={"checks": rows, "summary": {"login_item": summary,
                                                          "tailscale": tailscale}},
                        outcome=Outcome.NO_OP)


__all__ = [
    "LABEL", "PLIST_KEYS", "SERVE_ARGV", "TRASH_REASON", "agent", "build_serve", "install", "installed",
    "plist_path", "probe", "serve", "tailscale_address", "tailscale_status", "trash_row",
    "uninstall",
]
