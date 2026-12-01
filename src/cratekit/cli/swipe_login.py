"""``crate swipe serve --install``, ``--uninstall`` and ``--installed`` (U1008).

A login item keeps ``crate swipe serve`` running, so a phone always finds the
Mac: one launchd user agent, ``cratekit.swipe-serve``, runs the absolute
``crate swipe serve --port N`` at login and again whenever it exits. Only the
person's own LaunchAgents directory and GUI domain are touched, root is
refused, and off macOS all three refuse before anything is read or written.

It is the night schedule's agent (:mod:`cratekit.cli.schedule`, U295) under
another label: the same seams (the platform, the person, the LaunchAgents
directory, the absolute ``crate``, its environment, and ``launchctl``, the one
place a process starts, replaced in every test), read from that module at
each call; boot out, write, bootstrap, then read it loaded, and a failed load
leaves no plist once launchd reads it absent. :func:`answering` is the one
place the service is asked, one request to the loopback port. The verb is the
swipe module's ``swipe serve``, declared here over
:func:`cratekit.swipe.serve_cli.build_serve`, since the swipe package sits
below the cli layer and cannot import the schedule.

Layer: cli.
"""

from __future__ import annotations

import argparse
import plistlib
from pathlib import Path
from typing import Any

from cratekit.cli import schedule
from cratekit.cli.output import Envelope
from cratekit.core import config
from cratekit.core.cause import Outcome, refuse
from cratekit.core.exit_codes import Remedy

_ORIGIN = ("swipe", "serve")

#: The agent's launchd label, and the plist's file name.
LABEL = "cratekit.swipe-serve"
PLIST_NAME = f"{LABEL}.plist"

#: The words the agent runs after the absolute ``crate``, then ``--port N``.
SERVE_ARGV: tuple[str, ...] = ("swipe", "serve")

#: The declared state entry the agent's output is appended to.
LOG_KEY = "swipe_serve_log"

#: How long the one request to the service may take before it is read as silent.
PROBE_TIMEOUT = 2.0

#: The plist's mode: the person's own, read by launchd as them.
PLIST_MODE = 0o600

LOADED, NOT_LOADED, UNKNOWN = schedule.LOADED, schedule.NOT_LOADED, schedule.UNKNOWN
Answer = schedule.Answer


def plist_path() -> Path:
    return schedule.launch_agents_dir() / PLIST_NAME


def log_path() -> Path:
    return Path(config.state_path(LOG_KEY)).absolute()


def answering(port: int) -> bool:
    """Whether the swipe service answers on the loopback port, by one request, never a proxy.

    Only an HTTP answer naming the service's own ``Server`` reads as it; anything
    else on the port, HTTP or not, reads as silent.
    """
    import http.client  # noqa: PLC0415 - confined to the one seam
    import urllib.error  # noqa: PLC0415
    import urllib.request  # noqa: PLC0415

    from cratekit.swipe import service  # noqa: PLC0415 - only with the module on

    url = f"http://{service.LOOPBACK}:{port}/"
    # No proxy: a proxy's own error page would read as the service answering.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(url, timeout=PROBE_TIMEOUT) as reply:
            server = reply.headers.get("Server", "")
    except urllib.error.HTTPError as exc:  # an answer, if not a page
        server = exc.headers.get("Server", "") if exc.headers is not None else ""
    except (OSError, ValueError, http.client.HTTPException):
        return False
    return server.startswith(service.SERVER_NAME)


def _domain() -> str:
    return f"gui/{schedule.uid()}"


def _service() -> str:
    return f"{_domain()}/{LABEL}"


def agent(crate: Path, port: int, log: Path, env: dict[str, str]) -> dict[str, Any]:
    """The agent's plist: run at login, and again whenever it exits."""
    return {
        "Label": LABEL,
        "ProgramArguments": [str(crate), *SERVE_ARGV, "--port", str(port)],
        "RunAtLoad": True,
        "KeepAlive": True,
        "StandardOutPath": str(log),
        "StandardErrorPath": str(log),
        "EnvironmentVariables": dict(env),
    }


def installed_port(path: Path | None = None) -> int | None:
    """The port the installed agent serves, None when there is no plist of ours.

    ``ValueError`` when a plist is there but is not this agent's.
    """
    target = path if path is not None else plist_path()
    try:
        document = plistlib.loads(target.read_bytes())
    except FileNotFoundError:
        return None
    except Exception as exc:  # noqa: BLE001 - plistlib raises several unrelated types
        raise ValueError(f"{target} could not be read as a property list ({exc})") from None
    program = document.get("ProgramArguments") if isinstance(document, dict) else None
    if (
        not isinstance(document, dict)
        or document.get("Label") != LABEL
        or not isinstance(program, list)
        or len(program) != len(SERVE_ARGV) + 3
        or tuple(program[1:3]) != SERVE_ARGV
        or program[3] != "--port"
        or not str(program[4]).isdigit()
    ):
        raise ValueError(f"{target} is not the swipe service's agent")
    return int(program[4])


# ---------------------------------------------------------------------------
# The refusals
# ---------------------------------------------------------------------------


def _check_platform(flag: str) -> None:
    running = schedule.platform()
    if running != schedule.MACOS:
        raise refuse(
            "swipe-login-unsupported",
            f"crate swipe serve {flag} needs launchd, which is macOS's; this is {running}, "
            "so there is no login item here and nothing was read or written",
            steps=("keep crate swipe serve running with this platform's own service manager",),
            origin=_ORIGIN, detail={"platform": running},
        )
    if schedule.uid() == 0:
        raise refuse(
            "refused-by-policy",
            f"crate swipe serve {flag} runs as you, never as root, so the agent is yours "
            "and loads with your login",
            steps=(f"run crate swipe serve {flag} again as yourself",),
            origin=_ORIGIN, detail={"uid": 0},
        )


def _launchctl_failed(what: str, answer: Answer | None, **detail: Any) -> Exception:
    """The one refusal for launchctl; None when launchd held on after a bootout it took."""
    code, words = (0, "") if answer is None else (answer.code, answer.words)
    said = (
        "launchd still holds the agent after launchctl answered its bootout"
        if answer is None else f"launchctl answered {code}, {words or 'nothing'}"
    )
    return refuse(
        "swipe-login-launchctl-failed",
        f"{what}: {said}",
        steps=("read crate swipe serve --installed, then run the flag again",),
        origin=_ORIGIN,
        detail={"launchctl_code": code, "launchctl_words": words, **detail},
    )


def _unwritten(path: Path, exc: OSError, what: str, more: str = "") -> Exception:
    return refuse(
        "swipe-login-unwritten",
        f"the swipe service's agent could not be {what} at {path} ({exc}){more}",
        remedy=Remedy.GRANT_PATH_ACCESS, origin=_ORIGIN, detail={"plist": str(path)},
    )


def _boot_out(what: str) -> bool:
    """Boot the agent out if launchd may hold it; True when one was booted out."""
    before = schedule.loaded(_service())[0]
    if before == NOT_LOADED:
        return False
    out = schedule.launchctl("bootout", _service())
    after, check = schedule.loaded(_service())
    if after == NOT_LOADED:
        return before == LOADED or out.ok
    said: Answer | None = check if out.ok and after != LOADED else (None if out.ok else out)
    raise _launchctl_failed(what, said, state=after)


def _resolved_crate() -> Path:
    found = schedule.crate_path()
    if not schedule.crate_runs(found):
        raise refuse(
            "swipe-login-unwritten",
            f"the crate the agent would run, {found}, is not an executable file, so the "
            "login item would serve nothing; nothing was written",
            steps=("run crate swipe serve --install from the crate you installed",),
            origin=_ORIGIN, detail={"crate": str(found)},
        )
    return found


# ---------------------------------------------------------------------------
# The three flags, each returning (outcome word, rows, summary)
# ---------------------------------------------------------------------------


def _row(key: str, title: str, detail: str, status: str = "info") -> dict[str, Any]:
    return {"key": key, "title": title, "status": status, "detail": detail, "remedy": None}


def install(port: int) -> tuple[bool, list[dict[str, Any]], dict[str, Any]]:
    """Write the agent and load it. False first when it was already so, and nothing changed."""
    _check_platform("--install")
    if port == 0:
        raise refuse(
            "swipe-login-unwritten",
            "crate swipe serve --install needs a fixed port, since a phone and Tailscale's "
            "front find the service by it, and 0 picks another at every start; nothing was written",
            steps=("install with --port 8473, its default, or another fixed port",),
            origin=_ORIGIN, detail={"port": port},
        )
    crate = _resolved_crate()
    target, log = plist_path(), log_path()
    payload = plistlib.dumps(agent(crate, port, log, schedule.environment(crate)), sort_keys=True)
    summary: dict[str, Any] = {
        "label": LABEL, "plist": str(target), "port": port, "log": str(log),
        "argv": [str(crate), *SERVE_ARGV, "--port", str(port)],
    }
    try:
        same = target.read_bytes() == payload
    except FileNotFoundError:
        same = False
    except OSError as exc:
        raise _unwritten(target, exc, "read") from None
    if same and schedule.loaded(_service())[0] == LOADED:
        rows = [_row("swipe.login.agent", "agent", f"already installed at {target} and loaded, "
                     "nothing changed", "ok")]
        return False, rows, {**summary, "changed": False, "loaded": True}
    had_plist = target.exists()
    booted = _boot_out("the agent already installed could not be booted out")
    try:
        config.mkdir_private(log.parent)
        config.mkdir_mounted(target.parent)
        config.atomic_write_bytes(payload, target, mode=PLIST_MODE)
    except OSError as exc:
        stopped = (
            "; the agent installed before is booted out"
            + (" and its plist kept" if had_plist else "")
            + ", so nothing serves until the next login or an install that succeeds"
            if booted else ""
        )
        raise _unwritten(target, exc, "written", stopped) from None
    answer = schedule.launchctl("bootstrap", _domain(), str(target))
    state, check = schedule.loaded(_service()) if answer.ok else (UNKNOWN, answer)
    if state != LOADED:
        schedule.launchctl("bootout", _service())
        after, _after = schedule.loaded(_service())
        failed = answer if not answer.ok else check
        if after != NOT_LOADED:
            raise _launchctl_failed(
                "the swipe service's agent could not be loaded, and launchd may still hold it, "
                "so its plist is kept; crate swipe serve --uninstall takes it away",
                failed, plist=str(target), state=after,
            )
        try:
            target.unlink(missing_ok=True)
        except OSError as exc:
            raise _unwritten(target, exc, "removed") from None
        raise _launchctl_failed(
            "the swipe service's agent could not be loaded, so nothing is installed",
            failed, plist=str(target),
        )
    rows = [
        _row("swipe.login.agent", "agent", f"{target}, loaded into {_domain()}", "ok"),
        _row("swipe.login.runs", "runs", " ".join(summary["argv"])
             + ", at login and again whenever it exits"),
        _row("swipe.login.log", "log", str(log)),
    ]
    if booted or had_plist:
        rows.append(_row("swipe.login.replaced", "replaced", "the agent installed before was replaced"))
    return True, rows, {**summary, "changed": True, "loaded": True, "replaced": booted or had_plist}


def uninstall() -> tuple[bool, list[dict[str, Any]], dict[str, Any]]:
    """Boot the agent out and delete its plist. False first when nothing was there."""
    _check_platform("--uninstall")
    target = plist_path()
    try:
        installed_port(target)
    except ValueError as exc:
        booted = _boot_out("the agent could not be booted out")
        raise refuse(
            "swipe-login-unwritten",
            f"{exc}, so it is left where it is"
            + ("; the agent launchd held is booted out" if booted else "; nothing was removed"),
            steps=(f"look at {target} and remove it by hand if it is not wanted",),
            origin=_ORIGIN, detail={"plist": str(target), "booted_out": booted},
        ) from None
    had_plist = target.exists()
    booted = _boot_out("the agent could not be booted out, so its plist is kept")
    if had_plist:
        try:
            target.unlink(missing_ok=True)
        except OSError as exc:
            raise _unwritten(target, exc, "removed") from None
    summary = {"label": LABEL, "plist": str(target), "booted_out": booted, "deleted": had_plist}
    if not (booted or had_plist):
        rows = [_row("swipe.login.agent", "agent", "nothing installed, nothing removed")]
        return False, rows, {**summary, "changed": False}
    rows = [
        _row("swipe.login.agent", "agent", f"removed {target}" if had_plist else "no plist was there", "ok"),
        _row("swipe.login.loaded", "launchd", "booted out" if booted else "was not loaded"),
    ]
    return True, rows, {**summary, "changed": True}


def installed() -> tuple[bool, list[dict[str, Any]], dict[str, Any]]:
    """Whether the agent is installed, loaded and answering. Writes nothing."""
    _check_platform("--installed")
    target = plist_path()
    try:
        port, unreadable = installed_port(target), None
    except ValueError as exc:
        port, unreadable = None, str(exc)
    state, answer = schedule.loaded(_service())
    replying = answering(port) if port is not None else False
    rows: list[dict[str, Any]] = []
    if unreadable is not None:
        rows.append(_row("swipe.login.agent", "agent", unreadable, "fail"))
    elif port is None:
        rows.append(_row("swipe.login.agent", "agent", f"not installed, no plist at {target}"))
    else:
        rows.append(_row("swipe.login.agent", "agent", f"installed at {target}, port {port}", "ok"))
    if state == UNKNOWN:
        rows.append(_row("swipe.login.loaded", "launchd",
                         f"could not be read ({answer.code}, {answer.words or 'nothing said'})", "warn"))
    else:
        rows.append(_row("swipe.login.loaded", "launchd", state,
                         "ok" if state == LOADED else ("warn" if port is not None else "info")))
    if port is not None:
        rows.append(_row("swipe.login.answering", "answering",
                         f"the service answers on port {port}" if replying
                         else f"nothing answers on port {port}", "ok" if replying else "warn"))
    summary = {
        "label": LABEL, "plist": str(target), "installed": port is not None,
        "unreadable": unreadable, "port": port, "loaded": state, "answering": replying,
    }
    return False, rows, summary


# ---------------------------------------------------------------------------
# The verb: ``swipe serve``, with the three flags over the module's own parser
# ---------------------------------------------------------------------------


def build_serve(parser: argparse.ArgumentParser, entry: Any) -> None:
    """Declare ``swipe serve``: the module's own options, then the login item's."""
    from cratekit.swipe import serve_cli  # noqa: PLC0415 - only with the module on

    serve_cli.build_serve(parser, entry)
    item = parser.add_mutually_exclusive_group()
    item.add_argument("--install", action="store_true",
                      help="install a login item that runs this at login and again whenever it "
                      "exits, serving --port, which must not be 0 (macOS)")
    item.add_argument("--uninstall", action="store_true",
                      help="remove the login item (macOS)")
    item.add_argument("--installed", action="store_true",
                      help="say whether the login item is installed, loaded and answering, "
                      "and write nothing (macOS)")
    parser.set_defaults(_handler=serve)


def serve(ctx: Any) -> Envelope:
    """Serve until stopped, or install, remove or read the login item."""
    args = ctx.args
    if args.install:
        changed, rows, summary = install(args.port)
    elif args.uninstall:
        changed, rows, summary = uninstall()
    elif args.installed:
        changed, rows, summary = installed()
    else:
        from cratekit.swipe import serve_cli  # noqa: PLC0415 - only with the module on

        return serve_cli.serve(ctx)
    if ctx.progress is not None:
        for row in rows:
            ctx.progress(f"{row['title']}: {row['detail']}")
    return ctx.envelope(data={"checks": rows, "summary": {"login_item": summary}},
                        outcome=Outcome.OK if changed else Outcome.NO_OP)


__all__ = [
    "LABEL", "PLIST_NAME", "agent", "answering", "build_serve", "install", "installed",
    "installed_port", "serve", "uninstall",
]
