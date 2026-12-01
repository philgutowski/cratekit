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

from cratekit.core import config
from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import login_item, service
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
    monkeypatch.setattr(login_item, "platform", lambda: login_item.MACOS)
    monkeypatch.setattr(login_item, "launchctl", launchd)
    monkeypatch.setattr(login_item, "uid", lambda: UID)
    monkeypatch.setattr(login_item, "launch_agents_dir", lambda: agents)
    monkeypatch.setattr(login_item, "crate_path", lambda: crate)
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
    monkeypatch.setattr(login_item, "crate_path", lambda: tmp_path / "nowhere" / "crate")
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
    monkeypatch.setattr(login_item, "launch_agents_dir", lambda: agents)
    code, document = _run(flag)
    assert code == int(ExitCode.PRECONDITION)
    assert document["cause"]["reason"] == "swipe-login-unsupported"
    assert not agents.exists()


@pytest.mark.parametrize("flag", ["--install", "--uninstall", "--installed"])
def test_each_flag_refuses_root(flag, mac, agents, monkeypatch):
    monkeypatch.setattr(login_item, "uid", lambda: 0)
    code, document = _run(flag)
    assert code != int(ExitCode.OK) and document["cause"]["reason"] == "refused-by-policy"
    assert mac.calls == [] and not agents.exists()


def test_the_flags_are_exclusive(mac):
    code, _document = _run("--install", "--uninstall")
    assert code != int(ExitCode.OK)
    assert mac.calls == []


def test_the_suite_stands_launchd_in_for_every_test(_no_live_launchd):
    with pytest.raises(AssertionError, match="launchctl"):
        login_item.launchctl("print", SERVICE)
    assert _no_live_launchd == [f"print {SERVICE}"]
    _no_live_launchd.clear()
    assert login_item.platform() != login_item.MACOS
