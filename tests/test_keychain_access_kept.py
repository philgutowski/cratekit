"""U1054: a save by one Cratekit interpreter leaves the item readable by every approved one.

At sitting 116 an in place save by the checkout's interpreter left the item
unreadable, with no prompt allowed, by the night's and the installed copy's:
a data change through ``SecItemUpdate`` alone drops every other program from
the access list on the Mac. These drive ``core.secrets`` through the Security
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


@pytest.fixture
def mac(monkeypatch) -> FakeSecurity:
    """The seam bound to the double; ``fake.program`` is the interpreter running."""
    fake = FakeSecurity()
    monkeypatch.setattr(secrets, "_security", lambda: fake)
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


def test_a_save_by_one_interpreter_stays_readable_by_every_approved_one(mac, monkeypatch):
    mac.hold(SESSION, "old", "night")
    _index(SESSION)
    for program in PROGRAMS:
        _allow_as(mac, monkeypatch, program)

    mac.program = "checkout"
    secrets.set_json(SESSION, {"expiry": "refreshed"})

    assert mac.saved_with == tuple(sorted(PROGRAMS))
    for program in PROGRAMS:
        assert _readable_by(mac, program) == {SESSION: secrets.Access.READABLE}, program
    mac.program = "night"
    assert secrets.get_json(SESSION) == {"expiry": "refreshed"}
    assert secrets.access_not_kept() == ()


def test_with_no_interpreter_approved_a_save_still_locks_the_others_out(mac):
    """The double keeps the Mac's loss, so the test above proves the fix and not the double."""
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

    assert [call[0] for call in mac.calls] == ["update", "add", "read"]
    assert mac.items[SESSION]["allowed"] == set(PROGRAMS)
    assert _readable_by(mac, "night") == {SESSION: secrets.Access.READABLE}


def test_a_save_whose_access_is_refused_stores_the_value_and_names_the_item(mac):
    mac.hold(SESSION, "old", "night")
    _index(SESSION)
    secrets.approve("installed")
    mac.access_status = keychain_mac.PARAM
    before = len(secrets.access_not_kept())

    secrets.set(SESSION, CANARY)

    assert [call[0] for call in mac.calls] == ["update", "update", "read"]
    assert mac.items[SESSION]["value"] == CANARY
    assert secrets.access_not_kept()[before:] == (f"{SESSION} with Security status -50",)


def test_a_first_save_whose_access_is_refused_adds_plainly_and_names_the_item(mac):
    secrets.approve("installed")
    mac.access_status = keychain_mac.PARAM
    before = len(secrets.access_not_kept())

    secrets.set(SESSION, "first")

    assert [call[0] for call in mac.calls] == ["update", "add", "add", "read"]
    assert mac.items[SESSION] == {"value": "first", "allowed": {"night"}}
    assert secrets.access_not_kept()[before:] == (f"{SESSION} with Security status -50",)


def test_an_attended_first_save_the_person_denies_is_never_asked_twice(mac, monkeypatch):
    mac.access_status = keychain_mac.USER_CANCELED
    monkeypatch.setattr(secrets, "attended", lambda: True)
    before = len(secrets.access_not_kept())

    with pytest.raises(secrets.CredentialBackendUnavailable):
        secrets.set(SESSION, "first")

    assert [call[0] for call in mac.calls] == ["update", "add"]
    assert SESSION not in mac.items
    assert secrets.access_not_kept()[before:] == ()


def test_allow_with_nothing_recorded_records_no_interpreter(mac, monkeypatch):
    envelope = _allow_as(mac, monkeypatch, "installed")

    assert envelope["data"]["summary"]["approved"] is False
    assert secrets.approved_programs() == ()


def test_an_unattended_save_never_asks_on_either_call(mac):
    mac.hold(SESSION, "old", "installed")
    _index(SESSION)
    mac.access_status = keychain_mac.INTERACTION_NOT_ALLOWED

    with pytest.raises(secrets.KeychainApprovalNeeded):
        secrets.set(SESSION, "new")

    assert [call for call in mac.calls if call[0] == "update"] == [
        ("update", SESSION, False), ("update", SESSION, False),
    ]
    assert mac.items[SESSION]["value"] == "old"


def test_an_attended_save_the_person_denies_is_never_asked_twice(mac, monkeypatch):
    mac.hold(SESSION, "old", "installed")
    _index(SESSION)
    mac.answer = "deny"
    monkeypatch.setattr(secrets, "attended", lambda: True)

    with pytest.raises(secrets.CredentialBackendUnavailable):
        secrets.set(SESSION, "new")

    assert [call for call in mac.calls if call[0] == "update"] == [("update", SESSION, True)]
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
    mac.program = "checkout"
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


def test_the_verb_warns_by_name_and_never_carries_the_value(mac, tmp_path, caplog):
    mac.hold(SESSION, "old", "night")
    _index(SESSION)
    secrets.approve("installed")
    mac.access_status = keychain_mac.PARAM
    source = tmp_path / "session.txt"
    source.write_text(CANARY)

    with caplog.at_level(logging.DEBUG):
        envelope = exited(drive(["login", SESSION, "--from-file", str(source)]))

    (warning,) = [w for w in envelope["warnings"] if w["code"] == secrets.ACCESS_NOT_KEPT]
    assert f"{SESSION} with Security status -50" in warning["message"]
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
    assert mac.saved_with == ("night",)


# The real calls


def test_the_real_update_hands_an_access_naming_each_program_on_disk(bindings, tmp_path):
    present = [tmp_path / "night-python", tmp_path / "installed-python"]
    for path in present:
        path.write_text("")
    bindings.held = b"old"

    status = keychain_mac.MacSecurity().update(
        "cratekit", SESSION, "new", interaction=False,
        programs=(str(present[0]), str(present[1]), str(tmp_path / "removed-python")),
    )

    assert status == keychain_mac.OK
    assert bindings.held == b"new"
    assert bindings.trusts == (str(present[0]), str(present[1]))
    (update,) = [call for call in bindings.calls if call[0] == "SecItemUpdate"]
    assert set(update[2]) == {"kSecValueData", "kSecAttrAccess"}


def test_the_real_add_hands_the_access_too(bindings, tmp_path):
    program = tmp_path / "night-python"
    program.write_text("")

    status = keychain_mac.MacSecurity().add("cratekit", SESSION, "first", programs=(str(program),))

    assert status == keychain_mac.OK
    assert bindings.trusts == (str(program),)


def test_no_program_on_disk_saves_with_no_access_object(bindings, tmp_path):
    bindings.held = b"old"

    status = keychain_mac.MacSecurity().update(
        "cratekit", SESSION, "new", interaction=False, programs=(str(tmp_path / "gone"),),
    )

    assert status == keychain_mac.OK
    assert bindings.trusts is None
    assert not any(call[0] == "SecAccessCreate" for call in bindings.calls)


@pytest.mark.parametrize("refusing", ["trust_refuses", "access_refuses"])
def test_an_access_the_calls_refuse_changes_nothing_and_answers_their_status(
    bindings, tmp_path, refusing,
):
    program = tmp_path / "night-python"
    program.write_text("")
    setattr(bindings, refusing, -25291)
    bindings.held = b"old"

    real = keychain_mac.MacSecurity()
    assert real.update(
        "cratekit", SESSION, "new", interaction=False, programs=(str(program),),
    ) == -25291
    assert real.add("cratekit", SESSION, "new", programs=(str(program),)) == -25291
    assert bindings.held == b"old"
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
