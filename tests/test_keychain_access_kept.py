"""U1054, U1061: a save by one Cratekit interpreter leaves the item readable by every approved one.

At sitting 116 an in place save by the checkout's interpreter left the item
unreadable, with no prompt allowed, by the night's and the installed copy's;
at sitting 118 the same save carrying an access object naming all three
raised a password dialog per program and left the same loss. So no in place
change is trusted to keep the others: an unattended save of an item another
recorded interpreter reads leaves it untouched. These drive ``core.secrets`` through the Security
double of ``test_keychain_approval``, which models that loss, and the real
calls through its double of keyring's bindings. Every value is made up.
"""

from __future__ import annotations

import json
import logging

import pytest

from cratekit.core import config, keychain_mac, secrets
from tests import test_keychain_approval as approval
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_keychain_approval import CANARY, SESSION, FakeSecurity, _index

#: The double of keyring's bindings, bound here as this module's fixture.
bindings = approval.bindings

PROGRAMS = ("night", "installed", "checkout")

#: The real disk check, kept before any fixture stubs it.
ON_DISK = secrets._on_disk


@pytest.fixture
def mac(monkeypatch) -> FakeSecurity:
    """The seam bound to the double; ``fake.program`` is the interpreter running."""
    fake = FakeSecurity()
    monkeypatch.setattr(secrets, "_security", lambda: fake)
    # The interpreters are names, never paths; each is taken as on disk.
    monkeypatch.setattr(secrets, "_on_disk", lambda program: True)
    monkeypatch.setattr(secrets, "attended", lambda: False)
    monkeypatch.setattr(secrets, "interpreter", lambda: fake.program)
    return fake


def _allow_as(mac: FakeSecurity, monkeypatch, program: str) -> dict:
    """``crate keychain allow`` run at a terminal by ``program``."""
    mac.program = program
    monkeypatch.setattr(secrets, "attended", lambda: True)
    envelope = exited(drive(["keychain", "allow"]))
    monkeypatch.setattr(secrets, "attended", lambda: False)
    return envelope


def _readable_by(mac: FakeSecurity, program: str) -> dict[str, secrets.Access]:
    mac.program = program
    return secrets.access(interaction=False)


# The save


def test_the_save_u1054_made_raises_a_dialog_per_program_and_still_locks_the_others_out(mac):
    """The double keeps sitting 118's measurement, so the tests below prove the save."""
    mac.hold(SESSION, "old", *PROGRAMS)
    mac.program = "checkout"

    assert mac.update("cratekit", SESSION, "new", interaction=False, programs=PROGRAMS) == 0

    assert mac.dialogs == len(PROGRAMS)
    assert mac.items[SESSION]["allowed"] == {"checkout"}


def test_an_unattended_refresh_by_one_interpreter_stays_readable_by_every_other(mac, monkeypatch):
    """U1061: the night reads the session after the menu bar app's daytime sync."""
    mac.hold(SESSION, json.dumps({"expiry": "old"}), "night")
    _index(SESSION)
    for program in PROGRAMS:
        _allow_as(mac, monkeypatch, program)
    before = len(secrets.access_not_kept())

    mac.program = "checkout"
    with pytest.raises(secrets.KeychainSaveHeld) as held:
        secrets.set_json(SESSION, {"expiry": "refreshed"})

    assert SESSION in str(held.value)
    assert "2 other" in str(held.value)
    assert mac.dialogs == 0
    assert not any(call[0] in ("update", "add") for call in mac.calls)
    for program in PROGRAMS:
        assert _readable_by(mac, program) == {SESSION: secrets.Access.READABLE}, program
    assert secrets.get_json(SESSION) == {"expiry": "old"}
    assert secrets.access_not_kept()[before:] == ()


def test_an_attended_save_changes_the_value_only_and_names_the_item(mac, monkeypatch):
    """At a terminal the value is changed, with no dialog, and the loss is said by name."""
    mac.hold(SESSION, "old", *PROGRAMS)
    _index(SESSION)
    secrets.approve("night")
    mac.program = "checkout"
    monkeypatch.setattr(secrets, "attended", lambda: True)
    before = len(secrets.access_not_kept())

    secrets.set(SESSION, "new")

    assert mac.items[SESSION]["value"] == "new"
    assert mac.saved_with == ()
    assert mac.dialogs == 0
    assert secrets.access_not_kept()[before:] == (f"{SESSION} changed in place",)


def test_a_save_of_the_value_already_held_changes_nothing(mac):
    mac.hold(SESSION, "same", *PROGRAMS)
    _index(SESSION)
    secrets.approve("installed")
    before = len(secrets.access_not_kept())

    secrets.set(SESSION, "same")

    assert [call[0] for call in mac.calls] == ["read"]
    assert mac.items[SESSION]["allowed"] == set(PROGRAMS)
    assert secrets.access_not_kept()[before:] == ()


def test_with_no_other_interpreter_approved_an_unattended_save_changes_the_value(mac):
    """Nobody else is recorded, so nothing is held and nothing is said."""
    mac.hold(SESSION, "old", "night")
    _index(SESSION)
    secrets.approve("night")
    before = len(secrets.access_not_kept())

    secrets.set(SESSION, "new")

    assert mac.items[SESSION]["value"] == "new"
    assert secrets.access_not_kept()[before:] == ()


def test_with_no_interpreter_approved_a_save_still_locks_the_others_out(mac):
    """The double keeps the Mac's loss on a plain update too (sitting 116)."""
    mac.hold(SESSION, "old", *PROGRAMS)
    _index(SESSION)
    mac.program = "checkout"

    secrets.set(SESSION, "new")

    assert _readable_by(mac, "night") == {SESSION: secrets.Access.NEEDS_APPROVAL}


def test_a_first_save_adds_the_item_trusting_every_approved_interpreter(mac):
    secrets.approve("installed")
    secrets.approve("night")
    mac.program = "checkout"

    secrets.set(SESSION, "first")

    assert [call[0] for call in mac.calls] == ["read", "add", "read"]
    assert mac.items[SESSION]["allowed"] == set(PROGRAMS)
    assert _readable_by(mac, "night") == {SESSION: secrets.Access.READABLE}


def test_a_first_save_whose_access_is_refused_adds_plainly_and_names_the_item(mac):
    secrets.approve("installed")
    mac.access_status = keychain_mac.PARAM
    before = len(secrets.access_not_kept())

    secrets.set(SESSION, "first")

    assert [call[0] for call in mac.calls] == ["read", "add", "add", "read"]
    assert mac.items[SESSION] == {"value": "first", "allowed": {"night"}}
    assert secrets.access_not_kept()[before:] == (f"{SESSION} with Security status -50",)


def test_an_attended_first_save_the_person_denies_is_never_asked_twice(mac, monkeypatch):
    mac.access_status = keychain_mac.USER_CANCELED
    monkeypatch.setattr(secrets, "attended", lambda: True)
    before = len(secrets.access_not_kept())

    with pytest.raises(secrets.CredentialBackendUnavailable):
        secrets.set(SESSION, "first")

    assert [call[0] for call in mac.calls] == ["read", "add"]
    assert SESSION not in mac.items
    assert secrets.access_not_kept()[before:] == ()


def test_allow_with_nothing_recorded_records_no_interpreter(mac, monkeypatch):
    envelope = _allow_as(mac, monkeypatch, "installed")

    assert envelope["data"]["summary"]["approved"] is False
    assert secrets.approved_programs() == ()


def test_an_unattended_save_this_program_may_not_read_asks_nobody(mac):
    """Its own refusal wins over the hold: what to run is the allow verb."""
    mac.hold(SESSION, "old", "installed")
    _index(SESSION)
    secrets.approve("installed")

    with pytest.raises(secrets.KeychainApprovalNeeded):
        secrets.set(SESSION, "new")

    assert mac.calls == [("read", SESSION, False)], "never an update it may not read"
    assert mac.items[SESSION]["value"] == "old"


def test_an_attended_save_the_person_denies_is_never_asked_twice(mac, monkeypatch):
    mac.hold(SESSION, "old", "installed")
    _index(SESSION)
    secrets.approve("installed")
    mac.answer = "deny"
    monkeypatch.setattr(secrets, "attended", lambda: True)

    with pytest.raises(secrets.CredentialBackendUnavailable):
        secrets.set(SESSION, "new")

    assert mac.calls[0] == ("read", SESSION, False), "the first read never asks"
    assert [call for call in mac.calls if call[0] == "update"] == [("update", SESSION, True)]
    assert mac.items[SESSION]["value"] == "old"


def test_a_refresh_at_a_terminal_is_held_too(mac, monkeypatch):
    """Review round one: a person's account verb refreshing the session keeps the night reading.

    U1165: the refresh the shared item holds back is kept in the checkout's own copy.
    """
    mac.hold(SESSION, "old", *PROGRAMS)
    _index(SESSION)
    secrets.approve("night")
    mac.program = "checkout"
    monkeypatch.setattr(secrets, "attended", lambda: True)

    secrets.set(SESSION, "refreshed", refresh=True)

    assert mac.items[SESSION] == {"value": "old", "allowed": set(PROGRAMS)}
    assert secrets.get(SESSION) == "refreshed", "the checkout reads its own copy"
    assert _readable_by(mac, "night") == {SESSION: secrets.Access.READABLE}


def test_a_provider_refresh_at_a_terminal_is_noted_not_stored_and_the_night_still_reads(
    mac, monkeypatch, tmp_path,
):
    from cratekit.acquire import provider_session  # noqa: PLC0415

    mac.hold(SESSION, json.dumps({"access_token": "a", "refresh_token": "r"}), *PROGRAMS)
    _index(SESSION)
    secrets.approve("night")
    mac.program = "checkout"
    monkeypatch.setattr(secrets, "attended", lambda: True)
    path = tmp_path / "refreshed.json"
    path.write_text(json.dumps({"access_token": "b", "refresh_token": "r"}))

    assert provider_session.write_back(SESSION, path)

    assert secrets.get_json(SESSION)["access_token"] == "b", "kept in the checkout's own copy"
    mac.program = "night"
    assert secrets.get_json(SESSION) == {"access_token": "a", "refresh_token": "r"}


def test_a_recorded_interpreter_no_longer_on_disk_holds_nothing(mac, monkeypatch):
    """Review round one: an upgraded Python left in the record never blocks a save."""
    mac.hold(SESSION, "old", "night")
    _index(SESSION)
    secrets.approve("gone")
    monkeypatch.setattr(secrets, "_on_disk", lambda program: program != "gone")

    secrets.set(SESSION, "new", refresh=True)

    assert mac.items[SESSION]["value"] == "new"


def test_a_recorded_interpreter_on_disk_holds_a_refresh_and_a_removed_one_does_not(
    mac, monkeypatch, tmp_path,
):
    """Review round two: the disk check itself, with real paths and no stub."""
    # Never monkeypatch.undo(), which rolls back the autouse fixtures too.
    monkeypatch.setattr(secrets, "_on_disk", ON_DISK)
    night, installed = tmp_path / "night-python", tmp_path / "installed-python"
    night.write_text("")
    installed.write_text("")
    mac.program = str(night)
    mac.hold(SESSION, "old", str(night), str(installed))
    _index(SESSION)
    secrets.approve(str(installed))

    secrets.set(SESSION, "refreshed", refresh=True)
    assert mac.items[SESSION]["value"] == "old", "held, and kept in the own copy (U1165)"
    installed.unlink()
    secrets.set(SESSION, "again", refresh=True)

    assert mac.items[SESSION]["value"] == "again"
    assert secrets.get(SESSION) == "again", "the stale own copy answers nothing"


def test_a_held_login_names_no_keychain_backend_to_install(mac, tmp_path):
    """Review round one: the keychain works, so the remedy is to record it again."""
    mac.hold(SESSION, "old", *PROGRAMS)
    _index(SESSION)
    secrets.approve("installed")
    source = tmp_path / "session.txt"
    source.write_text(CANARY)

    code, envelope = drive(["login", SESSION, "--from-file", str(source)])

    assert code != 0
    assert envelope["cause"]["remediation"]["remedy"] == "set-credential"
    assert "nobody at a terminal" in envelope["cause"]["message"]
    assert CANARY not in json.dumps(envelope)
    assert mac.items[SESSION]["value"] == "old"


def _touch(capsys) -> str:
    """The sitting's keychain touch, run as a script in this process."""
    import runpy  # noqa: PLC0415 - the skill's script is run by path
    from pathlib import Path  # noqa: PLC0415

    root = Path(__file__).resolve().parents[1]
    runpy.run_path(str(root / ".claude/skills/attended-orchestrator/keychain_touch.py"))
    return capsys.readouterr().out


def test_the_sittings_keychain_touch_records_its_interpreter_once_every_item_reads(
    mac, monkeypatch, capsys,
):
    mac.hold(SESSION, CANARY, "night")
    _index(SESSION)
    monkeypatch.setattr(secrets, "attended", lambda: True)
    mac.program = "installed"

    said = _touch(capsys)

    assert secrets.approved_programs() == ("installed",)
    assert "approved installed" in said and CANARY not in said
    mac.program = "night"
    monkeypatch.setattr(secrets, "attended", lambda: False)
    with pytest.raises(secrets.KeychainSaveHeld):
        secrets.set(SESSION, "refreshed")
    assert _readable_by(mac, "installed") == {SESSION: secrets.Access.READABLE}


def test_the_sittings_keychain_touch_counts_an_absent_item_as_the_verb_does(
    mac, monkeypatch, capsys,
):
    mac.hold("discogs-token", CANARY, "night")
    _index(SESSION, "discogs-token")
    monkeypatch.setattr(secrets, "attended", lambda: True)
    mac.program = "installed"

    said = _touch(capsys)

    assert f"{SESSION} absent" in said
    assert secrets.approved_programs() == ("installed",)


def test_the_sittings_keychain_touch_records_nothing_when_an_item_is_denied(
    mac, monkeypatch, capsys,
):
    mac.hold(SESSION, CANARY, "night")
    _index(SESSION)
    monkeypatch.setattr(secrets, "attended", lambda: True)
    mac.answer = "deny"
    mac.program = "installed"

    said = _touch(capsys)

    assert secrets.approved_programs() == ()
    assert "approved" not in said


def test_the_verb_warns_by_name_and_never_carries_the_value(
    mac, tmp_path, caplog, monkeypatch,
):
    mac.hold(SESSION, "old", "night", "installed")
    _index(SESSION)
    secrets.approve("installed")
    monkeypatch.setattr(secrets, "attended", lambda: True)
    source = tmp_path / "session.txt"
    source.write_text(CANARY)

    with caplog.at_level(logging.DEBUG):
        envelope = exited(drive(["login", SESSION, "--from-file", str(source)]))

    (warning,) = [w for w in envelope["warnings"] if w["code"] == secrets.ACCESS_NOT_KEPT]
    assert f"{SESSION} changed in place" in warning["message"]
    assert "keychain allow" in warning["message"]
    assert CANARY not in json.dumps(envelope)
    assert CANARY not in caplog.text


def test_a_verb_after_an_earlier_lost_access_carries_no_warning_of_its_own(mac):
    """The warning is per verb: one this run's save met, never an earlier one."""
    secrets.approve("installed")
    mac.access_status = keychain_mac.PARAM
    secrets.set(SESSION, "earlier")
    assert secrets.access_not_kept()

    envelope = exited(drive(["keychain", "allow"]))

    assert all(w["code"] != secrets.ACCESS_NOT_KEPT for w in envelope["warnings"])


# The approval record


def test_allow_records_the_interpreter_once_every_item_reads(mac, monkeypatch):
    mac.hold(SESSION, CANARY, "night")
    _index(SESSION)

    envelope = _allow_as(mac, monkeypatch, "installed")

    assert envelope["data"]["summary"]["approved"] is True
    assert secrets.approved_programs() == ("installed",)
    assert CANARY not in config.state_path("keychain_programs").read_text()


def test_allow_records_nothing_when_an_item_is_denied(mac, monkeypatch):
    mac.hold(SESSION, CANARY, "night")
    _index(SESSION)
    mac.answer = "deny"

    envelope = _allow_as(mac, monkeypatch, "installed")

    assert envelope["data"]["summary"]["approved"] is False
    assert secrets.approved_programs() == ()


def test_allow_with_nobody_at_a_terminal_records_an_interpreter_every_item_already_allows(mac):
    """Every read with no prompt proves this interpreter is on each list."""
    mac.hold(SESSION, CANARY, "installed")
    _index(SESSION)
    mac.program = "installed"

    envelope = exited(drive(["keychain", "allow"]))

    assert envelope["data"]["summary"]["asked"] is False
    assert envelope["data"]["summary"]["approved"] is True
    assert secrets.approved_programs() == ("installed",)


def test_allow_with_nobody_at_a_terminal_records_nothing_while_an_item_needs_approval(mac):
    mac.hold(SESSION, CANARY, "night")
    _index(SESSION)
    mac.program = "installed"

    envelope = exited(drive(["keychain", "allow"]))

    assert envelope["data"]["summary"]["approved"] is False
    assert secrets.approved_programs() == ()


def test_approving_twice_keeps_one_entry_and_every_other(mac):
    secrets.approve("night")
    secrets.approve("installed")
    secrets.approve("night")

    assert secrets.approved_programs() == ("installed", "night")


@pytest.mark.parametrize(
    "text", ["", "not json", "[]", '{"programs": "night"}', '{"programs": [1, ""]}'],
)
def test_a_damaged_approval_record_is_none_approved_and_never_fails_a_save(mac, text):
    path = config.state_path("keychain_programs")
    config.mkdir_private(path.parent)
    path.write_text(text)

    assert secrets.approved_programs() == ()
    secrets.set(SESSION, "value")
    assert mac.saved_with == ("night",), "a first add trusts this interpreter alone"


# The real calls


def test_the_real_update_changes_the_value_alone_and_builds_no_access(bindings):
    """U1061: an access object on an update raised a dialog per program at sitting 118."""
    bindings.held = b"old"

    status = keychain_mac.MacSecurity().update("cratekit", SESSION, "new", interaction=False)

    assert status == keychain_mac.OK
    assert bindings.held == b"new"
    (update,) = [call for call in bindings.calls if call[0] == "SecItemUpdate"]
    assert set(update[2]) == {"kSecValueData"}
    assert not any(call[0] == "SecAccessCreate" for call in bindings.calls)


def test_the_real_add_hands_an_access_naming_each_program_on_disk(bindings, tmp_path):
    present = [tmp_path / "night-python", tmp_path / "installed-python"]
    for path in present:
        path.write_text("")

    status = keychain_mac.MacSecurity().add(
        "cratekit", SESSION, "first",
        programs=(str(present[0]), str(present[1]), str(tmp_path / "removed-python")),
    )

    assert status == keychain_mac.OK
    assert bindings.trusts == (str(present[0]), str(present[1]))


def test_no_program_on_disk_adds_with_no_access_object(bindings, tmp_path):
    status = keychain_mac.MacSecurity().add(
        "cratekit", SESSION, "first", programs=(str(tmp_path / "gone"),),
    )

    assert status == keychain_mac.OK
    assert bindings.trusts is None
    assert not any(call[0] == "SecAccessCreate" for call in bindings.calls)


@pytest.mark.parametrize("refusing", ["trust_refuses", "access_refuses"])
def test_an_access_the_calls_refuse_adds_nothing_and_answers_their_status(
    bindings, tmp_path, refusing,
):
    program = tmp_path / "night-python"
    program.write_text("")
    setattr(bindings, refusing, -25291)

    assert keychain_mac.MacSecurity().add(
        "cratekit", SESSION, "new", programs=(str(program),),
    ) == -25291
    assert not any(call[0].startswith("SecItem") for call in bindings.calls)


# The measurement a sitting runs


def _probe():
    import importlib.util  # noqa: PLC0415 - the script is loaded by path
    import sys  # noqa: PLC0415
    from pathlib import Path  # noqa: PLC0415

    path = Path(__file__).resolve().parents[1] / "scripts" / "keychain_access_probe.py"
    spec = importlib.util.spec_from_file_location("keychain_access_probe_for_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


DUMP = """keychain: "/private/tmp/probe.keychain-db"
class: "genp"
access: 2 entries
    entry 0:
        authorizations (6): decrypt derive export_clear export_wrapped mac sign
        don't-require-password
        description: cratekit-access-probe
        applications (2):
            0: /opt/night/bin/python3.12 (OK)
            1: /opt/installed/bin/python3.12 (OK)
    entry 1:
        authorizations (1): encrypt
        don't-require-password
        description: cratekit-access-probe
        applications: <null>
    entry 2:
        authorizations (1): change_acl
        don't-require-password
        description: cratekit-access-probe
        applications (1):
            0: /usr/bin/security (OK)
"""


def test_the_probe_reads_only_the_programs_allowed_to_decrypt():
    """The encrypt entry open to any program is on every item and says nothing."""
    assert _probe().trusted(DUMP) == [
        "/opt/installed/bin/python3.12", "/opt/night/bin/python3.12",
    ]


def test_the_probe_says_any_program_when_the_decrypt_entry_is_open():
    dump = DUMP.replace(
        "applications (2):\n            0: /opt/night/bin/python3.12 (OK)\n"
        "            1: /opt/installed/bin/python3.12 (OK)",
        "applications: <null>",
    )
    assert _probe().trusted(dump) == ["<any>"]


def test_the_probe_reads_no_application_from_an_empty_dump():
    assert _probe().trusted('keychain: "x"\nclass: "genp"\n') == []


def test_the_probe_refuses_off_macos_and_touches_no_keychain(monkeypatch, capsys):
    probe = _probe()
    monkeypatch.setattr(probe.sys, "platform", "linux")
    monkeypatch.setattr(probe, "_security", lambda *args: pytest.fail("a keychain was touched"))

    assert probe.main(["/opt/night/bin/python3.12"]) == 2
    assert "at the Mac" in capsys.readouterr().err


PARTITIONS = (
    '<?xml version="1.0"?><plist><dict><key>Partitions</key><array>'
    "<string>teamid:ABC</string><string>cdhash:0123</string></array></dict></plist>"
)


def _with_partitions(description: str) -> str:
    return DUMP + (
        "    entry 3:\n"
        "        authorizations (1): partition_id\n"
        "        don't-require-password\n"
        f"        description: {description}\n"
        "        applications: <null>\n"
    )


def test_the_probe_reads_the_partition_list_from_its_hex_description():
    dump = _with_partitions(PARTITIONS.encode().hex().upper())
    assert _probe().partitions(dump) == ["cdhash:0123", "teamid:ABC"]


def test_the_probe_gives_a_partition_description_that_is_not_hex_as_it_is():
    assert _probe().partitions(_with_partitions("teamid:ABC")) == ["teamid:ABC"]
    assert _probe().partitions(DUMP) == []


class _Mac:
    """Every call the probe makes, answered as an unlocked throwaway keychain would."""

    def __init__(self, reads: dict[str, str], wait_on: str = "") -> None:
        self.reads = reads
        self.wait_on = wait_on
        self.calls: list[list[str]] = []
        self.stdins: list[str] = []

    def __call__(self, args, input="", **_kwargs):
        import subprocess  # noqa: PLC0415

        self.calls.append(list(args))
        self.stdins.append(input)
        verb = args[1] if args[0] == "/usr/bin/security" else args[7]
        if verb == self.wait_on:
            raise subprocess.TimeoutExpired(args, 30)
        out = DUMP if verb == "dump-keychain" else ""
        if args[0] != "/usr/bin/security":
            out = "-25308\n" if verb == "update" else f"{self.reads[args[0]]}\n"
        return subprocess.CompletedProcess(args, 0, out, "")


def test_the_probe_changes_the_value_from_the_first_program_and_reads_as_each(monkeypatch):
    probe = _probe()
    mac = _Mac({"/opt/night/python": "0", "/opt/installed/python": "-25308"})
    monkeypatch.setattr(probe.subprocess, "run", mac)

    steps = probe.probe(["/opt/night/python", "/opt/installed/python"])

    (first, second) = steps
    assert first == "after the add"
    assert second == "after a value change by /opt/night/python (would ask)"
    assert steps[first]["reads"] == [
        "/opt/night/python: readable", "/opt/installed/python: would ask",
    ]
    security = [call[1] for call in mac.calls if call[0] == "/usr/bin/security"]
    assert "-U" not in [arg for call in mac.calls for arg in call], "no access is ever changed"
    assert security[0] == "create-keychain" and security[-1] == "delete-keychain"
    unlock = mac.calls[0][3]
    helpers = [i for i, call in enumerate(mac.calls) if call[0] != "/usr/bin/security"]
    assert all(mac.stdins[i] == unlock + "\n" for i in helpers), "every program holds the password"
    assert all(unlock not in mac.calls[i] for i in helpers), "never on a command line"


def test_the_probe_refuses_a_call_left_waiting_and_still_deletes_its_keychain(monkeypatch, capsys):
    probe = _probe()
    mac = _Mac({"/opt/night/python": "0"}, wait_on="dump-keychain")
    monkeypatch.setattr(probe.subprocess, "run", mac)
    monkeypatch.setattr(probe.sys, "platform", "darwin")

    assert probe.main(["/opt/night/python"]) == 1

    assert "refused and stopped" in capsys.readouterr().err
    assert mac.calls[-1][1] == "delete-keychain"
