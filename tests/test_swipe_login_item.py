"""U1008: a login item keeps ``crate swipe serve`` running, so the phone always finds the Mac.

``crate swipe serve --install`` writes one launchd user agent that runs the
service at login and again whenever it exits, ``--uninstall`` takes it away,
and ``--installed`` reads whether it is installed, loaded and answering. launchd
stands in whole (:class:`Launchd`), the platform reads macOS by :func:`mac`,
and the conftest seam fails a test that reaches the real launchctl.
"""

from __future__ import annotations

import json
import plistlib
from pathlib import Path
from typing import Any

import pytest

from cratekit.cli import schedule
from cratekit.cli import swipe_login as login_item
from cratekit.core import config
from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import service
from tests.test_swipe_deck import _drive, library  # noqa: F401 - the swipe module on

UID = 501
DOMAIN = f"gui/{UID}"
SERVICE = f"{DOMAIN}/{login_item.LABEL}"
REPOSITORY = Path(__file__).resolve().parents[1]


class Launchd:
    """launchctl standing in; ``fail`` maps a word to its answer, ``stuck`` keeps one loaded."""

    def __init__(self) -> None:
        self.loaded: dict[str, dict[str, Any]] = {}
        self.calls: list[tuple[str, ...]] = []
        self.fail: dict[str, login_item.Answer] = {}
        self.stuck = False

    def __call__(self, *args: str) -> login_item.Answer:
        self.calls.append(args)
        verb = args[0]
        if verb in self.fail:
            return self.fail[verb]
        if verb in ("print", "bootout"):
            assert args[1] == SERVICE, f"launchctl {verb} asked {args[1]}"
        if verb == "print":
            if login_item.LABEL in self.loaded:
                return login_item.Answer(0, "state = running")
            return login_item.Answer(113, "Could not find service")
        if verb == "bootstrap":
            assert args[1] == DOMAIN
            document = plistlib.loads(Path(args[2]).read_bytes())
            if document["Label"] in self.loaded:
                return login_item.Answer(5, "Bootstrap failed: 5: Input/output error")
            self.loaded[document["Label"]] = document
            return login_item.Answer(0, "")
        if verb == "bootout":
            if login_item.LABEL not in self.loaded:
                return login_item.Answer(3, "Boot-out failed: 3: No such process")
            if not self.stuck:
                del self.loaded[login_item.LABEL]
            return login_item.Answer(0, "")
        raise AssertionError(f"launchctl {verb} was not expected")

    def verbs(self) -> list[str]:
        return [call[0] for call in self.calls]


@pytest.fixture
def agents(tmp_path) -> Path:
    return tmp_path / "home" / "Library" / "LaunchAgents"


@pytest.fixture
def mac(monkeypatch, tmp_path, agents, library) -> Launchd:  # noqa: F811 - the fixture imported above
    """A Mac with the swipe module on: launchd standing in, LaunchAgents, a crate."""
    crate = tmp_path / "venv" / "bin" / "crate"
    crate.parent.mkdir(parents=True)
    crate.write_text("#!/bin/sh\n")
    crate.chmod(0o755)
    launchd = Launchd()
    monkeypatch.setattr(schedule, "platform", lambda: schedule.MACOS)
    monkeypatch.setattr(schedule, "launchctl", launchd)
    monkeypatch.setattr(schedule, "uid", lambda: UID)
    monkeypatch.setattr(schedule, "launch_agents_dir", lambda: agents)
    monkeypatch.setattr(schedule, "crate_path", lambda: crate)
    monkeypatch.setattr(login_item, "answering", lambda port: False)
    return launchd


def _run(*flags: str) -> tuple[int, dict[str, Any]]:
    code, out, err = _drive(["swipe", "serve", *flags])
    return code, json.loads(out or err or "{}")


def _plist(agents: Path) -> dict[str, Any]:
    return plistlib.loads((agents / login_item.PLIST_NAME).read_bytes())


def _strings(value: Any) -> list[str]:
    if isinstance(value, dict):
        return [s for item in value.values() for s in _strings(item)]
    if isinstance(value, list):
        return [s for item in value for s in _strings(item)]
    return [str(value)]


# ── install ──────────────────────────────────────────────────────────────────


def test_install_writes_an_agent_that_runs_at_login_and_again_on_exit(mac, agents):
    code, document = _run("--install")
    assert code == int(ExitCode.OK), document
    plist = _plist(agents)
    assert plist["RunAtLoad"] is True and plist["KeepAlive"] is True
    assert plist["ProgramArguments"][1:] == ["swipe", "serve", "--port", str(service.DEFAULT_PORT)]
    assert Path(plist["ProgramArguments"][0]).name == "crate"
    assert plist["StandardOutPath"] == plist["StandardErrorPath"]
    assert Path(plist["StandardOutPath"]) == Path(config.state_path(login_item.LOG_KEY)).absolute()
    assert (agents / login_item.PLIST_NAME).stat().st_mode & 0o777 == 0o600
    assert login_item.LABEL in mac.loaded
    summary = document["data"]["summary"]["login_item"]
    assert summary["changed"] is True and summary["loaded"] is True and summary["replaced"] is False


def test_install_names_the_port_it_was_given(mac, agents):
    code, _document = _run("--install", "--port", "9001")
    assert code == int(ExitCode.OK)
    assert _plist(agents)["ProgramArguments"][-2:] == ["--port", "9001"]


def test_install_twice_changes_nothing(mac, agents):
    assert _run("--install")[0] == int(ExitCode.OK)
    before = (agents / login_item.PLIST_NAME).read_bytes()
    mac.calls.clear()
    code, document = _run("--install")
    assert code == int(ExitCode.OK), document
    assert document["data"]["summary"]["login_item"]["changed"] is False
    assert (agents / login_item.PLIST_NAME).read_bytes() == before
    assert mac.verbs() == ["print"], "an unchanged install booted out or bootstrapped"


def test_install_with_another_port_replaces_the_agent(mac, agents):
    _run("--install")
    code, document = _run("--install", "--port", "9002")
    assert code == int(ExitCode.OK)
    assert document["data"]["summary"]["login_item"]["replaced"] is True
    assert _plist(agents)["ProgramArguments"][-1] == "9002"
    assert mac.loaded[login_item.LABEL]["ProgramArguments"][-1] == "9002"


def test_install_reloads_a_plist_launchd_does_not_hold(mac, agents):
    _run("--install")
    mac.loaded.clear()
    code, document = _run("--install")
    assert code == int(ExitCode.OK)
    assert document["data"]["summary"]["login_item"]["changed"] is True
    assert login_item.LABEL in mac.loaded


def test_a_failed_bootstrap_refuses_with_launchctls_words_and_leaves_no_plist(mac, agents):
    mac.fail["bootstrap"] = login_item.Answer(5, "Bootstrap failed: 5: Input/output error")
    code, document = _run("--install")
    assert code == int(ExitCode.PRECONDITION)
    cause = document["cause"]
    assert cause["reason"] == "swipe-login-launchctl-failed"
    assert "Input/output error" in cause["message"]
    assert not (agents / login_item.PLIST_NAME).exists()


def test_a_bootout_that_does_not_take_keeps_the_plist_and_refuses(mac, agents):
    _run("--install", "--port", "9003")
    mac.stuck = True
    code, document = _run("--install")
    assert code == int(ExitCode.PRECONDITION)
    assert document["cause"]["reason"] == "swipe-login-launchctl-failed"
    assert _plist(agents)["ProgramArguments"][-1] == "9003"


def test_the_plist_names_no_repository_path_and_no_credential(mac, agents, monkeypatch):
    monkeypatch.setenv("CRATEKIT_TEST_SECRET_TOKEN", "hunter2")
    _run("--install")
    plist = _plist(agents)
    strings = _strings(plist)
    assert not [s for s in strings if str(REPOSITORY) in s], strings
    assert "hunter2" not in " ".join(strings)
    assert set(plist) == {"Label", "ProgramArguments", "RunAtLoad", "KeepAlive",
                          "StandardOutPath", "StandardErrorPath", "EnvironmentVariables"}
    env = plist["EnvironmentVariables"]
    assert all(Path(v).is_absolute() for k, v in env.items() if k != "PATH")


def test_a_crate_that_is_not_executable_refuses_and_writes_nothing(mac, agents, tmp_path, monkeypatch):
    monkeypatch.setattr(schedule, "crate_path", lambda: tmp_path / "nowhere" / "crate")
    code, document = _run("--install")
    assert code == int(ExitCode.PRECONDITION)
    assert document["cause"]["reason"] == "swipe-login-unwritten"
    assert not agents.exists() and mac.calls == []


# ── uninstall ────────────────────────────────────────────────────────────────


def test_uninstall_boots_out_and_removes_the_agent(mac, agents):
    _run("--install")
    code, document = _run("--uninstall")
    assert code == int(ExitCode.OK), document
    assert not (agents / login_item.PLIST_NAME).exists()
    assert login_item.LABEL not in mac.loaded and "bootout" in mac.verbs()
    assert document["data"]["summary"]["login_item"]["changed"] is True


def test_uninstall_twice_says_nothing_was_there(mac, agents):
    _run("--install")
    _run("--uninstall")
    mac.calls.clear()
    code, document = _run("--uninstall")
    assert code == int(ExitCode.OK)
    assert document["data"]["summary"]["login_item"]["changed"] is False
    assert mac.verbs() == ["print"]


def test_uninstall_unloads_an_agent_with_no_plist(mac, agents):
    mac.loaded[login_item.LABEL] = {}
    code, document = _run("--uninstall")
    assert code == int(ExitCode.OK)
    assert document["data"]["summary"]["login_item"]["booted_out"] is True
    assert login_item.LABEL not in mac.loaded


def test_an_uninstall_launchd_refuses_keeps_the_plist(mac, agents):
    _run("--install")
    mac.stuck = True
    code, document = _run("--uninstall")
    assert code == int(ExitCode.PRECONDITION)
    assert document["cause"]["reason"] == "swipe-login-launchctl-failed"
    assert (agents / login_item.PLIST_NAME).exists()


# ── installed ────────────────────────────────────────────────────────────────


def test_installed_reports_nothing_when_nothing_is_installed(mac, agents):
    code, document = _run("--installed")
    assert code == int(ExitCode.OK)
    summary = document["data"]["summary"]["login_item"]
    assert summary["installed"] is False and summary["loaded"] == "not loaded"
    assert summary["answering"] is False and not agents.exists()


def test_installed_reports_installed_loaded_and_answering(mac, agents, monkeypatch):
    asked: list[int] = []
    monkeypatch.setattr(login_item, "answering", lambda port: asked.append(port) or True)
    _run("--install", "--port", "9004")
    before = (agents / login_item.PLIST_NAME).read_bytes()
    code, document = _run("--installed")
    assert code == int(ExitCode.OK)
    summary = document["data"]["summary"]["login_item"]
    assert summary == {**summary, "installed": True, "loaded": "loaded", "answering": True,
                       "port": 9004}
    assert asked == [9004]
    assert (agents / login_item.PLIST_NAME).read_bytes() == before


def test_installed_reads_silent_when_loaded_but_nothing_answers(mac, agents):
    _run("--install")
    code, document = _run("--installed")
    assert code == int(ExitCode.OK)
    summary = document["data"]["summary"]["login_item"]
    assert summary["loaded"] == "loaded" and summary["answering"] is False
    rows = {row["key"]: row for row in document["data"]["checks"]}
    assert rows["swipe.login.answering"]["status"] == "warn"


def test_installed_names_a_plist_that_is_not_the_agents(mac, agents):
    agents.mkdir(parents=True)
    (agents / login_item.PLIST_NAME).write_bytes(plistlib.dumps({"Label": "someone.else"}))
    code, document = _run("--installed")
    assert code == int(ExitCode.OK)
    summary = document["data"]["summary"]["login_item"]
    assert summary["installed"] is False and "not the swipe service" in summary["unreadable"]


def test_the_probe_reads_a_closed_port_as_silent():
    import socket

    with socket.socket() as held:
        held.bind((service.LOOPBACK, 0))
        port = held.getsockname()[1]
    assert login_item.answering(port) is False


# ── the refusals off macOS, and the flags ────────────────────────────────────


@pytest.mark.parametrize("flag", ["--install", "--uninstall", "--installed"])
def test_each_flag_refuses_off_macos_and_touches_nothing(flag, library, agents, monkeypatch):  # noqa: F811
    monkeypatch.setattr(schedule, "launch_agents_dir", lambda: agents)
    code, document = _run(flag)
    assert code == int(ExitCode.PRECONDITION)
    assert document["cause"]["reason"] == "swipe-login-unsupported"
    assert not agents.exists()


@pytest.mark.parametrize("flag", ["--install", "--uninstall", "--installed"])
def test_each_flag_refuses_root(flag, mac, agents, monkeypatch):
    monkeypatch.setattr(schedule, "uid", lambda: 0)
    code, document = _run(flag)
    assert code != int(ExitCode.OK) and document["cause"]["reason"] == "refused-by-policy"
    assert mac.calls == [] and not agents.exists()


def test_the_flags_are_exclusive(mac):
    code, _document = _run("--install", "--uninstall")
    assert code != int(ExitCode.OK)
    assert mac.calls == []


def test_the_login_item_reads_launchd_through_the_schedules_one_seam(_no_live_launchd):
    with pytest.raises(AssertionError, match="launchctl"):
        login_item.installed_port and schedule.launchctl("print", SERVICE)
    assert _no_live_launchd == [f"print {SERVICE}"]
    _no_live_launchd.clear()
    source = Path(login_item.__file__).read_text(encoding="utf-8")
    assert "subprocess" not in source


# ── review round one (U1008) ─────────────────────────────────────────────────


class _Answers:
    """A loopback HTTP server that answers every request with ``status``."""

    def __init__(self, status: int, server: str = service.SERVER_NAME) -> None:
        import http.server
        import threading

        code = status

        class Handler(http.server.BaseHTTPRequestHandler):
            server_version = server
            sys_version = ""

            def do_GET(self):  # noqa: N802
                self.send_response(code)
                self.end_headers()

            def log_message(self, *args):
                pass

        self.server = http.server.HTTPServer((service.LOOPBACK, 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


def _closed_port() -> int:
    import socket

    with socket.socket() as held:
        held.bind((service.LOOPBACK, 0))
        return held.getsockname()[1]


def test_the_probe_never_asks_through_a_proxy(monkeypatch):
    proxy = _Answers(502)
    try:
        monkeypatch.setenv("http_proxy", f"http://{service.LOOPBACK}:{proxy.port}")
        monkeypatch.setenv("HTTP_PROXY", f"http://{service.LOOPBACK}:{proxy.port}")
        monkeypatch.delenv("no_proxy", raising=False)
        monkeypatch.delenv("NO_PROXY", raising=False)
        assert login_item.answering(_closed_port()) is False
    finally:
        proxy.close()


def test_the_probe_reads_an_error_status_as_an_answer():
    answers = _Answers(404)
    try:
        assert login_item.answering(answers.port) is True
    finally:
        answers.close()


def test_install_refuses_port_zero_and_writes_nothing(mac, agents):
    code, document = _run("--install", "--port", "0")
    assert code == int(ExitCode.PRECONDITION)
    assert document["cause"]["reason"] == "swipe-login-unwritten"
    assert not agents.exists() and mac.calls == []


def test_installed_asks_the_port_even_when_launchd_does_not_hold_it(mac, agents, monkeypatch):
    _run("--install")
    mac.loaded.clear()
    asked: list[int] = []
    monkeypatch.setattr(login_item, "answering", lambda port: asked.append(port) or True)
    code, document = _run("--installed")
    assert code == int(ExitCode.OK)
    summary = document["data"]["summary"]["login_item"]
    assert summary["loaded"] == "not loaded" and summary["answering"] is True
    assert asked == [service.DEFAULT_PORT]


def test_an_unreadable_launchd_is_unknown_never_absent(mac, agents):
    _run("--install")
    mac.fail["print"] = login_item.Answer(1, "launchctl print failed")
    code, document = _run("--installed")
    assert code == int(ExitCode.OK)
    assert document["data"]["summary"]["login_item"]["loaded"] == "unknown"
    mac.calls.clear()
    code, document = _run("--install", "--port", "9010")
    assert code == int(ExitCode.PRECONDITION), "an unknown launchd was read as nothing to boot out"
    assert document["cause"]["reason"] == "swipe-login-launchctl-failed"


def test_a_bootstrap_launchd_does_not_read_loaded_refuses_and_removes_the_plist(mac, agents, monkeypatch):
    real = mac.__call__

    def silent_bootstrap(*args):
        if args[0] == "bootstrap":
            mac.calls.append(args)
            return login_item.Answer(0, "")
        return real(*args)

    monkeypatch.setattr(schedule, "launchctl", silent_bootstrap)
    code, document = _run("--install")
    assert code == int(ExitCode.PRECONDITION)
    assert document["cause"]["reason"] == "swipe-login-launchctl-failed"
    assert not (agents / login_item.PLIST_NAME).exists()


def test_a_failed_load_launchd_still_holds_keeps_the_plist(mac, agents, monkeypatch):
    real = mac.__call__

    def half_loaded(*args):
        if args[0] == "bootstrap":
            mac.calls.append(args)
            mac.loaded[login_item.LABEL] = {}
            mac.stuck = True
            return login_item.Answer(5, "Bootstrap failed: 5: Input/output error")
        return real(*args)

    monkeypatch.setattr(schedule, "launchctl", half_loaded)
    code, document = _run("--install")
    assert code == int(ExitCode.PRECONDITION)
    assert "plist is kept" in document["cause"]["message"]
    assert (agents / login_item.PLIST_NAME).exists()
    assert mac.verbs()[-2:] == ["bootout", "print"], "no cleanup bootout after the failed load"


def test_the_agent_carries_the_config_state_and_library_it_was_installed_with(mac, agents):
    _run("--install")
    env = _plist(agents)["EnvironmentVariables"]
    assert env[config.ENV_STATE_DIR] == str(Path(config.installation_state_dir()).absolute())
    assert env[config.ENV_CONFIG_DIR] == str(Path(config.config_dir()).absolute())
    import os

    assert env[config.ENV_LIBRARY_ROOT] == str(Path(os.environ[config.ENV_LIBRARY_ROOT]).absolute())
    assert Path(_plist(agents)["StandardOutPath"]).parent.is_dir()


def test_a_replace_whose_write_fails_says_the_old_agent_is_stopped(mac, agents, monkeypatch):
    _run("--install")

    def unwritable(*args, **kwargs):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(config, "atomic_write_bytes", unwritable)
    code, document = _run("--install", "--port", "9011")
    assert code == int(ExitCode.PRECONDITION)
    assert document["cause"]["reason"] == "swipe-login-unwritten"
    assert "nothing serves until the next login" in document["cause"]["message"]


def test_uninstall_leaves_a_plist_that_is_not_the_agents(mac, agents):
    agents.mkdir(parents=True)
    (agents / login_item.PLIST_NAME).write_bytes(plistlib.dumps({"Label": "someone.else"}))
    code, document = _run("--uninstall")
    assert code == int(ExitCode.PRECONDITION)
    assert (agents / login_item.PLIST_NAME).exists() and "bootout" not in mac.verbs()


# ── review round two (U1008) ─────────────────────────────────────────────────


def test_the_probe_reads_another_http_server_as_silent():
    other = _Answers(200, server="SimpleHTTP/0.6")
    try:
        assert login_item.answering(other.port) is False
    finally:
        other.close()


def test_the_probe_reads_a_listener_that_is_not_http_as_silent():
    import socket
    import threading

    listener = socket.socket()
    listener.bind((service.LOOPBACK, 0))
    listener.listen(1)
    port = listener.getsockname()[1]

    def banner():
        connection, _address = listener.accept()
        with connection:
            connection.sendall(b"SSH-2.0-OpenSSH_9.6\r\n")

    threading.Thread(target=banner, daemon=True).start()
    try:
        assert login_item.answering(port) is False
    finally:
        listener.close()


def test_a_fresh_install_whose_write_fails_says_nothing_of_an_earlier_agent(mac, agents, monkeypatch):
    def unwritable(*args, **kwargs):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(config, "atomic_write_bytes", unwritable)
    code, document = _run("--install")
    assert code == int(ExitCode.PRECONDITION)
    assert "booted out" not in document["cause"]["message"]


def test_a_replace_with_no_plist_does_not_claim_one_was_kept(mac, agents, monkeypatch):
    mac.loaded[login_item.LABEL] = {}

    def unwritable(*args, **kwargs):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(config, "atomic_write_bytes", unwritable)
    code, document = _run("--install")
    assert code == int(ExitCode.PRECONDITION)
    message = document["cause"]["message"]
    assert "booted out" in message and "plist kept" not in message


def test_uninstall_stops_the_agent_even_when_its_plist_is_not_readable(mac, agents):
    _run("--install")
    (agents / login_item.PLIST_NAME).write_bytes(b"<plist")
    code, document = _run("--uninstall")
    assert code == int(ExitCode.PRECONDITION)
    assert login_item.LABEL not in mac.loaded
    assert (agents / login_item.PLIST_NAME).exists()
    assert "booted out" in document["cause"]["message"]
