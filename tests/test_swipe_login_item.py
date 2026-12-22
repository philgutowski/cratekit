"""U1008: a login item keeps ``crate swipe serve`` running, so the phone always finds the Mac.

``--install`` writes one launchd agent that runs the absolute ``crate swipe serve
--port N`` at login and whenever it exits, ``--uninstall`` takes it away, and
``--installed`` reads it back. launchd stands in whole (:class:`FakeLaunchd`),
the platform reads macOS only under :func:`mac`, and the loopback probe is
answered by the test, so nothing reaches the real launchd or a real port.
"""

from __future__ import annotations

import argparse
import os
import plistlib
from pathlib import Path
from typing import Any

import pytest

from cratekit.cli import registry, schedule, swipe_login
from cratekit.core import config
from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import service
from tests._sync_builders import exited
from tests.cli_drive import drive

UID = 502
DOMAIN = f"gui/{UID}"
SERVICE = f"{DOMAIN}/{swipe_login.LABEL}"
REPO = Path(__file__).resolve().parent.parent


class FakeLaunchd:
    """launchctl for the login item alone; ``answers`` overrides a verb, ``held`` keeps it loaded."""

    def __init__(self) -> None:
        self.agents: dict[str, dict[str, Any]] = {}
        self.said: list[tuple[str, ...]] = []
        self.answers: dict[str, schedule.Answer] = {}
        self.held = False

    def __call__(self, *args: str) -> schedule.Answer:
        self.said.append(args)
        word, target = args[0], args[1]
        if word in self.answers:
            return self.answers[word]
        if word == "bootstrap":
            assert target == DOMAIN, target
            label = plistlib.loads(Path(args[2]).read_bytes())["Label"]
            self.agents[label] = plistlib.loads(Path(args[2]).read_bytes())
            return schedule.Answer(0, "")
        assert target == SERVICE, f"launchctl {word} named {target}, not the login item"
        present = swipe_login.LABEL in self.agents
        if word == "print":
            return schedule.Answer(0, "state = running") if present else schedule.Answer(
                schedule.NOT_LOADED_CODE, "Could not find service")
        if word == "bootout":
            if present and not self.held:
                del self.agents[swipe_login.LABEL]
            return schedule.Answer(0, "") if present else schedule.Answer(3, "No such process")
        raise AssertionError(f"launchctl {word} was not expected")

    def words(self) -> list[str]:
        return [call[0] for call in self.said]


@pytest.fixture
def crate(tmp_path) -> Path:
    path = tmp_path / "bin" / "crate"
    path.parent.mkdir(parents=True)
    path.write_text("#!/bin/sh\n")
    path.chmod(0o755)
    return path


@pytest.fixture
def agents(tmp_path) -> Path:
    return tmp_path / "home" / "Library" / "LaunchAgents"


@pytest.fixture
def probed(monkeypatch) -> list[int]:
    """The ports the probe was asked; it answers for none until a test says so."""
    asked: list[int] = []

    def answer(port: int) -> bool:
        asked.append(port)
        return False

    monkeypatch.setattr(swipe_login, "probe", answer)
    return asked


#: What the fake ``tailscale status --json`` says for this Mac (U1011).
TAILNET = {"BackendState": "Running", "Self": {"DNSName": "mac.example.ts.net."}}


@pytest.fixture
def tailnet(monkeypatch) -> list[tuple[Any, str]]:
    """The answer ``tailscale status`` gives, the real one never run; a test
    replaces the one answer to say something else."""
    answer: list[tuple[Any, str]] = [(TAILNET, "")]
    monkeypatch.setattr(swipe_login, "tailscale_status", lambda: answer[0])
    return answer


@pytest.fixture
def mac(monkeypatch, crate, agents, probed, tailnet) -> FakeLaunchd:
    launchd = FakeLaunchd()
    monkeypatch.setattr(schedule, "platform", lambda: schedule.MACOS)
    monkeypatch.setattr(schedule, "launchctl", launchd)
    monkeypatch.setattr(schedule, "uid", lambda: UID)
    monkeypatch.setattr(schedule, "launch_agents_dir", lambda: agents)
    monkeypatch.setattr(schedule, "crate_path", lambda: crate)
    return launchd


def _plist(agents: Path) -> dict[str, Any]:
    return plistlib.loads((agents / swipe_login.PLIST_NAME).read_bytes())


def _summary(envelope: dict) -> dict[str, Any]:
    return envelope["data"]["summary"]["login_item"]


def _reason(envelope: dict) -> str:
    return envelope["cause"]["reason"]


def test_serve_carries_the_three_flags_and_writes_no_library():
    entry = registry.entry("swipe.serve")
    assert entry.module == "cratekit.cli.swipe_login" and entry.builder == "build_serve"
    assert entry.writes == frozenset() and not entry.destructive and entry.gates == ()
    parser = argparse.ArgumentParser()
    swipe_login.build_serve(parser, entry)
    assert {"--install", "--uninstall", "--installed", "--port"} <= set(
        parser._option_string_actions)
    with pytest.raises(SystemExit):
        parser.parse_args(["--install", "--uninstall"])


def test_install_writes_one_agent_kept_alive_from_login_and_loads_it(mac, agents, crate):
    envelope = exited(drive(["swipe", "serve", "--install"]))

    document = _plist(agents)
    assert set(document) == swipe_login.PLIST_KEYS
    assert document["KeepAlive"] is True and document["RunAtLoad"] is True
    port = str(service.DEFAULT_PORT)
    assert document["ProgramArguments"] == [str(crate), "swipe", "serve", "--port", port]
    log = config.state_path("swipe_serve_log")
    assert document["StandardOutPath"] == document["StandardErrorPath"] == str(log)
    assert log.parent.is_dir() and str(config.installation_state_dir()) in str(log)
    assert (agents / swipe_login.PLIST_NAME).stat().st_mode & 0o777 == 0o600
    assert mac.words() == ["print", "bootstrap", "print"]
    assert swipe_login.LABEL in mac.agents
    assert _summary(envelope)["changed"] is True and _summary(envelope)["replaced"] is False


def test_install_names_the_port_asked_for(mac, agents, crate):
    exited(drive(["swipe", "serve", "--install", "--port", "9001"]))
    assert _plist(agents)["ProgramArguments"][-2:] == ["--port", "9001"]


def test_install_twice_changes_nothing(mac, agents):
    exited(drive(["swipe", "serve", "--install"]))
    before = (agents / swipe_login.PLIST_NAME).read_bytes()
    mac.said.clear()

    envelope = exited(drive(["swipe", "serve", "--install"]))

    assert mac.words() == ["print"], "a second install booted out or bootstrapped"
    assert (agents / swipe_login.PLIST_NAME).read_bytes() == before
    assert _summary(envelope)["changed"] is False
    assert envelope["outcome"] == "no_op"


def test_install_on_another_port_replaces_the_one_loaded(mac, agents):
    exited(drive(["swipe", "serve", "--install"]))
    mac.said.clear()

    envelope = exited(drive(["swipe", "serve", "--install", "--port", "9002"]))

    assert mac.words() == ["print", "bootout", "print", "bootstrap", "print"]
    assert _plist(agents)["ProgramArguments"][-1] == "9002"
    assert mac.agents[swipe_login.LABEL]["ProgramArguments"][-1] == "9002"
    assert _summary(envelope)["replaced"] is True


def test_install_over_a_plist_launchd_does_not_hold_loads_it(mac, agents):
    exited(drive(["swipe", "serve", "--install"]))
    del mac.agents[swipe_login.LABEL]
    mac.said.clear()

    exited(drive(["swipe", "serve", "--install"]))

    assert mac.words() == ["print", "bootstrap", "print"]
    assert swipe_login.LABEL in mac.agents


def test_uninstall_unloads_and_removes_it(mac, agents):
    exited(drive(["swipe", "serve", "--install"]))
    mac.said.clear()

    envelope = exited(drive(["swipe", "serve", "--uninstall"]))

    assert mac.words() == ["print", "bootout", "print"]
    assert swipe_login.LABEL not in mac.agents
    assert not (agents / swipe_login.PLIST_NAME).exists()
    assert _summary(envelope)["removed"] is True and _summary(envelope)["booted_out"] is True


def test_uninstall_with_nothing_installed_is_a_no_op(mac, agents):
    envelope = exited(drive(["swipe", "serve", "--uninstall"]))
    assert mac.words() == ["print"]
    assert _summary(envelope)["removed"] is False and envelope["outcome"] == "no_op"


def test_uninstall_removes_a_plist_launchd_does_not_hold(mac, agents):
    exited(drive(["swipe", "serve", "--install"]))
    del mac.agents[swipe_login.LABEL]
    mac.said.clear()

    envelope = exited(drive(["swipe", "serve", "--uninstall"]))

    assert mac.words() == ["print"] and not (agents / swipe_login.PLIST_NAME).exists()
    assert _summary(envelope)["booted_out"] is False


def test_uninstall_keeps_the_plist_when_launchd_still_holds_it(mac, agents):
    exited(drive(["swipe", "serve", "--install"]))
    mac.held = True

    envelope = exited(drive(["swipe", "serve", "--uninstall"]), ExitCode.PRECONDITION)

    assert _reason(envelope) == "swipe-login-item-launchctl-failed"
    assert (agents / swipe_login.PLIST_NAME).exists()


@pytest.mark.parametrize("flag", ["--install", "--uninstall", "--installed"])
def test_a_platform_without_launchd_refuses_and_writes_nothing(flag, monkeypatch, agents,
                                                                crate, probed):
    monkeypatch.setattr(schedule, "launch_agents_dir", lambda: agents)
    monkeypatch.setattr(schedule, "crate_path", lambda: crate)

    envelope = exited(drive(["swipe", "serve", flag]), ExitCode.PRECONDITION)

    assert _reason(envelope) == "swipe-login-item-unsupported"
    assert envelope["cause"]["detail"]["platform"] == schedule.platform()
    assert not agents.exists() and probed == []


@pytest.mark.parametrize("flag", ["--install", "--uninstall", "--installed"])
def test_root_is_refused(flag, mac, monkeypatch, agents):
    monkeypatch.setattr(schedule, "uid", lambda: 0)
    envelope = exited(drive(["swipe", "serve", flag]), ExitCode.REFUSED_BY_POLICY)
    assert _reason(envelope) == "refused-by-policy"
    assert mac.said == [] and not agents.exists()


def test_launchctl_failing_to_bootstrap_refuses_with_its_words_and_leaves_nothing(mac, agents):
    mac.answers["bootstrap"] = schedule.Answer(5, "Bootstrap failed: 5: Input/output error")

    envelope = exited(drive(["swipe", "serve", "--install"]), ExitCode.PRECONDITION)

    assert _reason(envelope) == "swipe-login-item-launchctl-failed"
    assert envelope["cause"]["detail"] == {
        "launchctl_code": 5, "launchctl_words": "Bootstrap failed: 5: Input/output error"}
    assert "Input/output error" in envelope["cause"]["message"]
    assert not (agents / swipe_login.PLIST_NAME).exists()


def test_install_refuses_before_writing_when_launchd_cannot_be_read(mac, agents):
    mac.answers["print"] = schedule.Answer(1, "launchd is busy")

    envelope = exited(drive(["swipe", "serve", "--install"]), ExitCode.PRECONDITION)

    assert _reason(envelope) == "swipe-login-item-launchctl-failed"
    assert not (agents / swipe_login.PLIST_NAME).exists()
    assert mac.words() == ["print"]


def test_a_bootstrap_whose_bootout_does_not_take_keeps_the_plist(mac, agents, monkeypatch):
    real = mac.__call__

    def stubborn(*args: str) -> schedule.Answer:
        if args[0] == "bootstrap":
            mac.said.append(args)
            mac.agents[swipe_login.LABEL] = {}
            return schedule.Answer(0, "")
        if args[0] == "print" and len(mac.said) >= 2:
            mac.said.append(args)
            return schedule.Answer(1, "launchd is busy")
        return real(*args)

    monkeypatch.setattr(schedule, "launchctl", stubborn)

    envelope = exited(drive(["swipe", "serve", "--install"]), ExitCode.PRECONDITION)

    assert _reason(envelope) == "swipe-login-item-launchctl-failed"
    assert "plist is kept" in envelope["cause"]["message"]
    assert (agents / swipe_login.PLIST_NAME).exists()


def test_port_zero_is_refused_at_install(mac, agents):
    envelope = exited(drive(["swipe", "serve", "--install", "--port", "0"]), ExitCode.PRECONDITION)
    assert _reason(envelope) == "swipe-login-item-port-unfixed"
    assert mac.said == [] and not agents.exists()


def test_a_crate_that_does_not_run_is_refused(mac, monkeypatch, tmp_path, agents):
    monkeypatch.setattr(schedule, "crate_path", lambda: tmp_path / "nowhere" / "crate")
    envelope = exited(drive(["swipe", "serve", "--install"]), ExitCode.PRECONDITION)
    assert _reason(envelope) == "swipe-login-item-crate-unresolved"
    assert not agents.exists()


def test_the_plist_names_no_repository_path_and_no_credential(mac, agents, monkeypatch):
    # The plist rightly names where each binary was found; a cloud session's rclone sits in
    # the checkout (U1176), so this reads the install with no checkout directory on PATH.
    outside = [one for one in os.environ.get("PATH", "").split(os.pathsep)
               if one and not Path(one).resolve().is_relative_to(REPO.resolve())]
    monkeypatch.setenv("PATH", os.pathsep.join(outside))
    monkeypatch.setenv("CRATEKIT_SOUNDCLOUD_TOKEN", "secret-value")
    exited(drive(["swipe", "serve", "--install"]))
    written = (agents / swipe_login.PLIST_NAME).read_bytes()
    assert str(REPO).encode() not in written
    assert b"secret-value" not in written
    assert set(_plist(agents)["EnvironmentVariables"]) <= schedule.allowed_names()


def test_installed_reports_installed_loaded_and_answering(mac, agents, monkeypatch):
    exited(drive(["swipe", "serve", "--install", "--port", "9003"]))
    asked: list[int] = []
    monkeypatch.setattr(swipe_login, "probe", lambda port: asked.append(port) or True)
    mac.said.clear()

    envelope = exited(drive(["swipe", "serve", "--installed"]))

    summary = _summary(envelope)
    assert summary["installed"] is True and summary["loaded"] == schedule.LOADED
    assert summary["answering"] is True and summary["port"] == 9003 and asked == [9003]
    assert summary["problems"] == [] and envelope["outcome"] == "no_op"
    assert mac.words() == ["print"], "--installed wrote or loaded something"


def test_installed_with_nothing_installed_says_so(mac, agents, probed):
    envelope = exited(drive(["swipe", "serve", "--installed"]))
    summary = _summary(envelope)
    assert summary["installed"] is False and summary["loaded"] == schedule.NOT_LOADED
    assert summary["answering"] is False and probed == [service.DEFAULT_PORT]
    assert not agents.exists()


def test_installed_says_unknown_when_launchd_cannot_be_read(mac, agents):
    exited(drive(["swipe", "serve", "--install"]))
    mac.answers["print"] = schedule.Answer(1, "launchd is busy")

    envelope = exited(drive(["swipe", "serve", "--installed"]))

    assert _summary(envelope)["loaded"] == schedule.UNKNOWN
    row = next(r for r in envelope["data"]["checks"] if r["key"] == "swipe.loaded")
    assert row["status"] == "warn" and "launchd is busy" in row["detail"]


def test_installed_names_a_plist_that_is_not_the_login_item(mac, agents, crate):
    exited(drive(["swipe", "serve", "--install"]))
    document = _plist(agents)
    document["KeepAlive"] = False
    document["ProgramArguments"] = [str(crate), "sync", "night"]
    (agents / swipe_login.PLIST_NAME).write_bytes(plistlib.dumps(document))

    envelope = exited(drive(["swipe", "serve", "--installed"]))

    problems = _summary(envelope)["problems"]
    assert any("not crate swipe serve" in p for p in problems)
    assert any("not kept running" in p for p in problems)


def test_the_probe_reads_a_closed_port_as_silent():
    import socket

    with socket.socket() as held:
        held.bind((service.LOOPBACK, 0))
        port = held.getsockname()[1]
    assert swipe_login.probe(port) is False


def test_the_login_item_names_the_service_port_and_address():
    assert (swipe_login.DEFAULT_PORT, swipe_login.LOOPBACK) == (service.DEFAULT_PORT,
                                                                service.LOOPBACK)


def test_the_night_schedule_still_names_its_own_agent():
    assert schedule._service().endswith("/" + schedule.LABEL)
    assert schedule._service(swipe_login.LABEL).endswith("/cratekit.swipe-serve")


def test_uninstall_boots_out_an_item_launchd_holds_with_no_plist(mac, agents):
    mac.agents[swipe_login.LABEL] = {}

    envelope = exited(drive(["swipe", "serve", "--uninstall"]))

    assert mac.words() == ["print", "bootout", "print"] and swipe_login.LABEL not in mac.agents
    assert _summary(envelope)["booted_out"] is True and _summary(envelope)["deleted"] is False


def test_a_bootout_that_does_not_take_says_launchd_still_holds_it(mac, agents):
    exited(drive(["swipe", "serve", "--install"]))
    mac.held = True

    envelope = exited(drive(["swipe", "serve", "--install", "--port", "9004"]),
                      ExitCode.PRECONDITION)

    assert "launchd still holds the login item" in envelope["cause"]["message"]
    assert _plist(agents)["ProgramArguments"][-1] == str(service.DEFAULT_PORT)


def test_a_replace_that_fails_to_load_says_the_earlier_item_is_gone(mac, agents):
    exited(drive(["swipe", "serve", "--install"]))
    mac.answers["bootstrap"] = schedule.Answer(5, "Bootstrap failed")

    envelope = exited(drive(["swipe", "serve", "--install", "--port", "9005"]),
                      ExitCode.PRECONDITION)

    assert "loaded before it is off and removed too" in envelope["cause"]["message"]
    assert not (agents / swipe_login.PLIST_NAME).exists()
    assert mac.words()[-2:] == ["bootout", "print"], "the failed load was not booted out"


def test_a_plist_that_cannot_be_written_is_refused(mac, agents):
    (agents / swipe_login.PLIST_NAME).mkdir(parents=True)

    envelope = exited(drive(["swipe", "serve", "--install"]), ExitCode.PRECONDITION)

    assert _reason(envelope) == "swipe-login-item-unwritten"
    assert "bootstrap" not in mac.words()


def test_a_plist_that_cannot_be_removed_is_refused(mac, agents):
    (agents / swipe_login.PLIST_NAME / "inside").mkdir(parents=True)
    envelope = exited(drive(["swipe", "serve", "--uninstall"]), ExitCode.PRECONDITION)
    assert _reason(envelope) == "swipe-login-item-unwritten"


@pytest.mark.parametrize(("edit", "words"), [
    (lambda d: d.update(Label="cratekit.other"), "keys differ"),
    (lambda d: d.update(Extra=True), "keys differ"),
    (lambda d: d.update(RunAtLoad=False), "not kept running"),
    (lambda d: d["ProgramArguments"].__setitem__(-1, "70000"), "not crate swipe serve"),
    (lambda d: d["ProgramArguments"].__setitem__(-1, "\u00b2"), "not crate swipe serve"),
    (lambda d: d["ProgramArguments"].__setitem__(0, "/bin/sh"), "not crate swipe serve"),
    (lambda d: d["ProgramArguments"].__setitem__(0, "/nowhere/crate"), "not an executable"),
])
def test_installed_names_each_way_a_plist_differs(edit, words, mac, agents):
    exited(drive(["swipe", "serve", "--install"]))
    document = _plist(agents)
    edit(document)
    (agents / swipe_login.PLIST_NAME).write_bytes(plistlib.dumps(document))

    envelope = exited(drive(["swipe", "serve", "--installed"]))

    assert any(words in p for p in _summary(envelope)["problems"]), _summary(envelope)
    row = next(r for r in envelope["data"]["checks"] if r["key"] == "swipe.login_item")
    assert row["status"] == "warn"


def test_installed_reads_a_list_that_is_not_a_plist_document(mac, agents):
    agents.mkdir(parents=True)
    (agents / swipe_login.PLIST_NAME).write_bytes(plistlib.dumps(["not", "a", "dict"]))
    envelope = exited(drive(["swipe", "serve", "--installed"]))
    assert _summary(envelope)["problems"] == ["the plist is not a property list"]


def test_installed_warns_when_the_plist_is_there_and_not_loaded(mac, agents):
    exited(drive(["swipe", "serve", "--install"]))
    del mac.agents[swipe_login.LABEL]
    envelope = exited(drive(["swipe", "serve", "--installed"]))
    row = next(r for r in envelope["data"]["checks"] if r["key"] == "swipe.loaded")
    assert row["status"] == "warn" and row["detail"] == "not loaded"


@pytest.mark.parametrize(("verb", "flag"), [("show", "--installed"), ("remove", "--uninstall")])
def test_the_core_schedule_verbs_reach_the_login_item(verb, flag, mac, agents):
    exited(drive(["swipe", "serve", "--install"]))
    mac.said.clear()

    envelope = exited(drive(["schedule", verb, "--swipe-serve"]))

    assert envelope["data"]["summary"]["login_item"]["label"] == swipe_login.LABEL
    if verb == "remove":
        assert not (agents / swipe_login.PLIST_NAME).exists()
        assert swipe_login.LABEL not in mac.agents
    else:
        assert _summary(envelope)["installed"] is True and mac.words() == ["print"]


def test_the_core_verb_names_itself_in_a_refusal(monkeypatch, probed):
    envelope = exited(drive(["schedule", "remove", "--swipe-serve"]), ExitCode.PRECONDITION)
    assert _reason(envelope) == "swipe-login-item-unsupported"
    assert "crate schedule remove --swipe-serve" in envelope["cause"]["message"]


@pytest.mark.parametrize("name", ["schedule.show", "schedule.remove"])
def test_the_core_verbs_stay_core_so_the_module_switched_off_cannot_hide_them(name):
    """Round one's blocking finding: the item must stay reachable with the swipe module off."""
    assert registry.entry(name).module_id is None


def test_launchd_unreadable_after_an_answered_bootout_keeps_the_plist(mac, agents,
                                                                     monkeypatch):
    exited(drive(["swipe", "serve", "--install"]))
    real = mac.__call__

    def unreadable_after_bootout(*args: str) -> schedule.Answer:
        if args[0] == "print" and "bootout" in mac.words():
            mac.said.append(args)
            return schedule.Answer(5, "Input/output error")
        return real(*args)

    monkeypatch.setattr(schedule, "launchctl", unreadable_after_bootout)
    envelope = exited(drive(["swipe", "serve", "--uninstall"]), ExitCode.PRECONDITION)

    assert _reason(envelope) == "swipe-login-item-launchctl-failed"
    assert "launchctl answered 5, Input/output error" in envelope["cause"]["message"]
    assert (agents / swipe_login.PLIST_NAME).exists()


def test_the_core_show_with_nothing_installed_probes_the_default_port(mac, agents, probed):
    envelope = exited(drive(["schedule", "show", "--swipe-serve"]))
    assert _summary(envelope)["port"] == service.DEFAULT_PORT and probed == [8473]


# ── U1011: the Tailscale address the menu bar app shows ──────────────────────


def test_installed_names_the_macs_tailscale_address(mac, agents):
    envelope = exited(drive(["swipe", "serve", "--installed"]))
    tailscale = envelope["data"]["summary"]["tailscale"]
    assert tailscale == {"address": "https://mac.example.ts.net", "said": ""}
    [row] = [r for r in envelope["data"]["checks"] if r["key"] == "swipe.tailscale"]
    assert row["detail"] == "https://mac.example.ts.net" and row["status"] == "ok"


@pytest.mark.parametrize(
    ("answer", "said"),
    [
        ((None, "tailscale is not installed"), "tailscale is not installed"),
        (({"BackendState": "Stopped", "Self": {"DNSName": "mac.example.ts.net."}}, ""),
         "tailscale is not running (Stopped)"),
        (({"BackendState": "Running", "Self": {"DNSName": ""}}, ""),
         "tailscale gives this Mac no MagicDNS name"),
        (({"BackendState": "Running"}, ""), "tailscale gives this Mac no MagicDNS name"),
        (([], ""), "tailscale status printed no status"),
    ],
)
def test_no_tailscale_address_says_why_and_is_never_a_clean_row(mac, agents, tailnet, answer, said):
    tailnet[0] = answer
    envelope = exited(drive(["swipe", "serve", "--installed"]))
    assert envelope["data"]["summary"]["tailscale"] == {"address": None, "said": said}
    [row] = [r for r in envelope["data"]["checks"] if r["key"] == "swipe.tailscale"]
    assert row["status"] == "warn" and said in row["detail"]


def test_the_tailscale_seam_says_a_missing_command(monkeypatch, tmp_path):
    import shutil

    monkeypatch.setattr(shutil, "which", lambda name: None)
    monkeypatch.setattr(swipe_login, "TAILSCALE_PATHS", (str(tmp_path / "absent"),))
    assert swipe_login.tailscale_status() == (None, "tailscale is not installed")


def test_the_tailscale_seam_reads_a_command_and_says_its_failure(monkeypatch, tmp_path):
    import shutil

    fake = tmp_path / "tailscale"
    fake.write_text('#!/bin/sh\n[ "$1 $2" = "status --json" ] || exit 9\n'
                    'echo \'{"BackendState": "Running", "Self": {"DNSName": "m.ts.net."}}\'\n')
    fake.chmod(0o755)
    monkeypatch.setattr(shutil, "which", lambda name: str(fake))
    assert swipe_login.tailscale_address() == {"address": "https://m.ts.net", "said": ""}
    fake.write_text("#!/bin/sh\necho logged out >&2\nexit 1\n")
    assert swipe_login.tailscale_status() == (None, "tailscale status answered 1, logged out")
    fake.write_text("#!/bin/sh\necho not json\n")
    assert swipe_login.tailscale_status() == (None, "tailscale status printed no JSON")


def _fake_tailscale(path, body):
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(0o755)
    return path


def test_the_tailscale_seam_runs_the_binary_as_its_command_line_tool(monkeypatch, tmp_path):
    import shutil

    monkeypatch.delenv("TAILSCALE_BE_CLI", raising=False)
    monkeypatch.delenv("TERM", raising=False)
    fake = _fake_tailscale(tmp_path / "Tailscale",
                           '[ "$TAILSCALE_BE_CLI" = 1 ] || { echo window >&2; exit 7; }\n'
                           'echo \'{"BackendState": "Running", "Self": {"DNSName": "m.ts.net."}}\'\n')
    monkeypatch.setattr(shutil, "which", lambda name: None)
    monkeypatch.setattr(swipe_login, "TAILSCALE_PATHS", (str(fake),))
    assert swipe_login.tailscale_address() == {"address": "https://m.ts.net", "said": ""}


def test_a_tailscale_that_times_out_is_said_not_raised(monkeypatch, tmp_path):
    import shutil

    fake = _fake_tailscale(tmp_path / "tailscale", "exec sleep 5\n")
    monkeypatch.setattr(shutil, "which", lambda name: str(fake))
    monkeypatch.setattr(swipe_login, "TAILSCALE_TIMEOUT", 0.2)
    document, said = swipe_login.tailscale_status()
    assert document is None
    assert said.startswith("tailscale could not be run (") and "timed out" in said


def test_a_tailscale_on_path_comes_before_the_mac_apps_binary(monkeypatch, tmp_path):
    import shutil

    # Each fake in its own folder: on a case insensitive Mac volume a
    # ``tailscale`` and a ``Tailscale`` in one folder are one file (U1056).
    (tmp_path / "bin").mkdir()
    (tmp_path / "Tailscale.app" / "Contents" / "MacOS").mkdir(parents=True)
    on_path = _fake_tailscale(tmp_path / "bin" / "tailscale", 'echo \'{"from": "path"}\'\n')
    app = _fake_tailscale(tmp_path / "Tailscale.app" / "Contents" / "MacOS" / "Tailscale",
                          'echo \'{"from": "app"}\'\n')
    assert str(on_path).casefold() != str(app).casefold()
    monkeypatch.setattr(shutil, "which", lambda name: str(on_path) if name == "tailscale" else None)
    monkeypatch.setattr(swipe_login, "TAILSCALE_PATHS", (str(app),))
    assert swipe_login.tailscale_status() == ({"from": "path"}, "")
    monkeypatch.setattr(shutil, "which", lambda name: None)
    assert swipe_login.tailscale_status() == ({"from": "app"}, "")


# R-2297: launchd answers a bootout before the item has gone.


class Lingering:
    """The login item's launchd, still printing it loaded for ``prints`` reads after a bootout."""

    def __init__(self, mac: FakeLaunchd, prints: int) -> None:
        self.mac, self.left, self.leaving = mac, prints, False

    def __call__(self, *args: str) -> schedule.Answer:
        if args[0] == "bootout" and swipe_login.LABEL in self.mac.agents:
            self.mac.said.append(args)
            self.leaving = True
            return schedule.Answer(0, "")
        if args[0] == "print" and self.leaving:
            if self.left:
                self.mac.said.append(args)
                self.left -= 1
                return schedule.Answer(0, "state = running")
            self.mac.agents.pop(swipe_login.LABEL, None)
            self.leaving = False
        return self.mac(*args)


@pytest.fixture
def pauses(monkeypatch) -> list[float]:
    waited: list[float] = []
    monkeypatch.setattr(schedule, "pause", waited.append)
    return waited


def _reads_after_bootout(mac: FakeLaunchd) -> int:
    words = mac.words()
    return words[len(words) - words[::-1].index("bootout"):].count("print")


def test_an_uninstall_whose_bootout_settles_on_the_third_read_removes_the_plist(
        mac, agents, monkeypatch, pauses):
    exited(drive(["swipe", "serve", "--install"]))
    monkeypatch.setattr(schedule, "launchctl", Lingering(mac, prints=2))

    envelope = exited(drive(["swipe", "serve", "--uninstall"]))

    assert _summary(envelope)["booted_out"] is True
    assert not (agents / swipe_login.PLIST_NAME).exists()
    assert _reads_after_bootout(mac) == 3
    assert pauses == [schedule.SETTLE_EVERY, schedule.SETTLE_EVERY]


def test_a_replace_whose_bootout_settles_late_installs_the_new_port(mac, agents, monkeypatch,
                                                                     pauses):
    exited(drive(["swipe", "serve", "--install"]))
    monkeypatch.setattr(schedule, "launchctl", Lingering(mac, prints=4))

    envelope = exited(drive(["swipe", "serve", "--install", "--port", "9006"]))

    assert _summary(envelope)["replaced"] is True
    assert _plist(agents)["ProgramArguments"][-1] == "9006"
    assert len(pauses) == 4


def test_a_bootout_that_never_settles_refuses_after_the_bound_and_keeps_the_plist(
        mac, agents, pauses):
    exited(drive(["swipe", "serve", "--install"]))
    mac.held = True

    envelope = exited(drive(["swipe", "serve", "--uninstall"]), ExitCode.PRECONDITION)

    assert "launchd still holds the login item" in envelope["cause"]["message"]
    assert (agents / swipe_login.PLIST_NAME).exists()
    assert _reads_after_bootout(mac) == 1 + schedule.SETTLE_READS
    assert pauses == [schedule.SETTLE_EVERY] * schedule.SETTLE_READS
    assert schedule.SETTLE_EVERY * schedule.SETTLE_READS <= 5


def test_an_unreadable_launchd_after_a_bootout_is_never_waited_into_absent(
        mac, agents, monkeypatch, pauses):
    exited(drive(["swipe", "serve", "--install"]))
    real = mac.__call__

    def unreadable_after_bootout(*args: str) -> schedule.Answer:
        if args[0] == "print" and "bootout" in mac.words():
            mac.said.append(args)
            return schedule.Answer(5, "Input/output error")
        return real(*args)

    monkeypatch.setattr(schedule, "launchctl", unreadable_after_bootout)
    envelope = exited(drive(["swipe", "serve", "--uninstall"]), ExitCode.PRECONDITION)

    assert "launchctl answered 5" in envelope["cause"]["message"]
    assert (agents / swipe_login.PLIST_NAME).exists()
    assert _reads_after_bootout(mac) == 1 and pauses == []


def test_a_failed_load_whose_bootout_settles_late_still_removes_the_plist(
        mac, agents, monkeypatch, pauses):
    lingering = Lingering(mac, prints=1)

    def bootstrap_then_fail(*args: str) -> schedule.Answer:
        if args[0] == "bootstrap":
            mac(*args)
            return schedule.Answer(5, "Bootstrap failed")
        return lingering(*args)

    monkeypatch.setattr(schedule, "launchctl", bootstrap_then_fail)
    envelope = exited(drive(["swipe", "serve", "--install"]), ExitCode.PRECONDITION)

    assert "so nothing is installed" in envelope["cause"]["message"]
    assert not (agents / swipe_login.PLIST_NAME).exists()
    assert pauses == [schedule.SETTLE_EVERY]
