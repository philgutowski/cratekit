"""U1013: a save keeps every program a keychain item allows, and nobody waits on a prompt.

The cloud has no macOS keychain, so these drive ``core.secrets`` against a
double at the Security call boundary that keeps an access list per item, as
macOS does. The Mac proves the real calls at an attended sitting.
"""

from __future__ import annotations

import dataclasses

import pytest

from cratekit.acquire import provider_session
from cratekit.cli import doctor, sync_night
from cratekit.cli.doctor_model import _Inputs
from cratekit.core import keychain_mac, secrets
from cratekit.core.exit_codes import ExitCode, Remedy
from tests import doctor_machines
from tests import test_sync_night as night
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_sync_land import _refused

#: The night suite's library and clock, bound here as this module's fixtures.
plain = night.plain
at_night = night.at_night

#: The real seam chooser, kept before the autouse fixture switches it off.
REAL_SECURITY = secrets._security

SESSION = str(secrets.Credential.PROVIDER_SESSION)
#: A value that must never appear in anything printed, logged or raised.
CANARY = '{"access_token": "canary-7f3a-never-printed"}'


class FakeSecurity:
    """The Security calls on items that each keep a list of allowed programs.

    ``program`` is the interpreter making the calls. A read or save by a
    program not on the list refuses when interaction is not allowed; with it
    allowed, ``answer`` is the person's: Always Allow adds the program.
    """

    def __init__(self, program: str = "night") -> None:
        self.program = program
        self.answer = "always-allow"
        self.items: dict[str, dict] = {}
        self.calls: list[tuple[str, str, bool | None]] = []
        self.status: int | None = None

    def hold(self, name: str, value: str, *allowed: str) -> None:
        self.items[name] = {"value": value, "allowed": set(allowed)}

    def _admit(self, item: dict, interaction: bool) -> int:
        if self.program in item["allowed"]:
            return keychain_mac.OK
        if not interaction:
            return keychain_mac.INTERACTION_NOT_ALLOWED
        if self.answer != "always-allow":
            return keychain_mac.USER_CANCELED
        item["allowed"].add(self.program)
        return keychain_mac.OK

    def read(self, service, account, *, interaction):
        self.calls.append(("read", account, interaction))
        item = self.items.get(account)
        if item is None:
            return keychain_mac.ITEM_NOT_FOUND, None
        status = self._admit(item, interaction)
        return (status, item["value"]) if status == keychain_mac.OK else (status, None)

    def update(self, service, account, value, *, interaction):
        self.calls.append(("update", account, interaction))
        if self.status is not None:
            return self.status
        item = self.items.get(account)
        if item is None:
            return keychain_mac.ITEM_NOT_FOUND
        status = self._admit(item, interaction)
        if status == keychain_mac.OK:
            item["value"] = value
        return status

    def add(self, service, account, value):
        self.calls.append(("add", account, None))
        self.items[account] = {"value": value, "allowed": {self.program}}
        return keychain_mac.OK


@pytest.fixture
def mac(monkeypatch) -> FakeSecurity:
    """The macOS seam bound to the double, run unattended unless a test says otherwise."""
    fake = FakeSecurity()
    monkeypatch.setattr(secrets, "_security", lambda: fake)
    monkeypatch.setattr(secrets, "attended", lambda: False)
    return fake


def _index(*names: str) -> None:
    secrets._index_write(names)


# The save


def test_saving_an_existing_item_again_keeps_every_program_it_allows(mac):
    mac.hold(SESSION, "old", "night", "installed", "checkout")
    _index(SESSION)

    secrets.set_json(SESSION, {"access_token": "new"})

    assert mac.items[SESSION]["allowed"] == {"night", "installed", "checkout"}
    assert secrets.get_json(SESSION) == {"access_token": "new"}
    assert [call[0] for call in mac.calls[:2]] == ["update", "read"]
    assert all(call[0] != "add" for call in mac.calls)


def test_a_first_save_adds_the_item_and_records_its_name(mac):
    secrets.set(SESSION, "first")

    assert mac.items[SESSION] == {"value": "first", "allowed": {"night"}}
    assert [call[0] for call in mac.calls] == ["update", "add", "read"]
    assert secrets.exists(SESSION)


def test_a_save_the_keychain_will_not_make_in_place_is_refused_and_never_deleted(mac):
    mac.hold(SESSION, "old", "night", "installed")
    mac.status = -25299  # errSecDuplicateItem, a status the policy has no answer for

    with pytest.raises(secrets.CredentialBackendUnavailable) as raised:
        secrets.set(SESSION, "new")

    assert "Security status -25299" in str(raised.value)
    assert mac.items[SESSION] == {"value": "old", "allowed": {"night", "installed"}}
    assert [call[0] for call in mac.calls] == ["update"]


def test_an_unattended_save_this_program_may_not_make_stops_and_changes_nothing(mac):
    mac.hold(SESSION, "old", "installed")

    with pytest.raises(secrets.KeychainApprovalNeeded) as raised:
        secrets.set(SESSION, CANARY)

    assert raised.value.cause.reason == secrets.APPROVAL_NEEDED
    assert raised.value.cause.detail["action"] == "save"
    assert mac.items[SESSION]["value"] == "old"
    assert not secrets.exists(SESSION)


# The read


def test_an_unattended_read_of_an_item_not_allowing_this_program_stops_at_once(mac):
    mac.hold(SESSION, CANARY, "installed")

    with pytest.raises(secrets.KeychainApprovalNeeded) as raised:
        secrets.get(SESSION)

    cause = raised.value.cause
    assert cause.reason == secrets.APPROVAL_NEEDED
    assert int(cause.code) == int(ExitCode.PRECONDITION)
    assert cause.remediation.remedy is Remedy.ALLOW_KEYCHAIN_ACCESS
    assert cause.detail == {
        "credential": SESSION, "interpreter": secrets.interpreter(), "action": "read",
    }
    assert SESSION in cause.message and secrets.interpreter() in cause.message
    assert "keychain allow" in cause.remediation.steps[0]
    assert mac.calls == [("read", SESSION, False)]
    assert "canary" not in repr(cause)


def test_the_unattended_refusal_is_not_turned_into_authenticate_again(mac, monkeypatch):
    """No provider client is made: the read refuses before one could be."""
    mac.hold(SESSION, CANARY, "installed")
    made = []
    monkeypatch.setattr(provider_session, "sweep_orphans", lambda: made.append("swept"))

    with pytest.raises(secrets.KeychainApprovalNeeded):
        with provider_session.materialised_session():
            made.append("opened")

    assert made == []


def test_an_attended_read_lets_macos_ask_and_reads_the_value(mac, monkeypatch):
    monkeypatch.setattr(secrets, "attended", lambda: True)
    mac.hold(SESSION, "value", "installed")

    assert secrets.get(SESSION) == "value"
    assert mac.calls == [("read", SESSION, True)]


def test_an_absent_item_is_a_missing_credential(mac):
    with pytest.raises(secrets.CredentialMissing):
        secrets.get(SESSION)


def test_an_unknown_read_status_is_the_keychain_unavailable(mac, monkeypatch):
    monkeypatch.setattr(mac, "read", lambda *a, **k: (-25291, None))

    with pytest.raises(secrets.CredentialBackendUnavailable) as raised:
        secrets.get(SESSION)

    assert "SecurityStatus" in str(raised.value)


def test_off_the_macos_backend_keyring_is_used_as_before(_isolate_keychain):
    secrets.set(SESSION, "plain")

    assert _isolate_keychain[(secrets.SERVICE, SESSION)] == "plain"
    assert secrets.access(interaction=False) is None


def test_the_seam_is_chosen_only_for_keyrings_macos_backend(monkeypatch):
    from keyring.backends import fail, macOS

    monkeypatch.setattr(keychain_mac, "MacSecurity", lambda: "the seam")
    monkeypatch.setattr(secrets.keyring, "get_keyring", lambda: fail.Keyring())
    assert REAL_SECURITY() is None
    monkeypatch.setattr(secrets.keyring, "get_keyring", lambda: macOS.Keyring())
    assert REAL_SECURITY() == "the seam"


def test_a_seam_that_cannot_load_leaves_keyring_in_charge(monkeypatch):
    from keyring.backends import macOS

    def _no_framework():
        raise OSError("no Security framework")

    monkeypatch.setattr(keychain_mac, "MacSecurity", _no_framework)
    monkeypatch.setattr(secrets.keyring, "get_keyring", lambda: macOS.Keyring())
    assert REAL_SECURITY() is None


# The night


def test_the_nights_line_and_last_carry_the_cause_and_the_allow_command(plain, mac, monkeypatch):
    mac.hold(SESSION, CANARY, "installed")
    with pytest.raises(secrets.KeychainApprovalNeeded) as raised:
        secrets.get(SESSION)
    cause = raised.value.cause
    land = {"checks": [], "summary": {"pass_run": "pass-1"}}
    cause = dataclasses.replace(cause, detail={**cause.detail, "sync_land": land})
    night._standing(monkeypatch, _refused(cause))

    drive(["sync", "night"])

    record = night._status()
    assert record["outcome"] == sync_night.STOPPED
    assert record["reason"] == secrets.APPROVAL_NEEDED
    assert f"stopped, {secrets.APPROVAL_NEEDED}" in record["line"]
    assert record["line"].endswith(f"run {secrets.allow_command()} and answer Always Allow "
                                   f"for each item it asks about")
    last = exited(drive(["sync", "night", "--last"]))
    assert secrets.APPROVAL_NEEDED in last["data"]["summary"]["night"]["line"]
    assert secrets.APPROVAL_NEEDED in night._doctor_row(plain).detail
    assert "canary" not in str(record) and "canary" not in str(last)


# Doctor


def _approval_row(**probes) -> doctor.Finding:
    inputs = _Inputs(None, None, doctor_machines.green(**probes))
    (check,) = [c for c in doctor.CHECKS if c.key == "keychain.approval"]
    return doctor.answer(check, inputs)


def test_doctor_reads_every_item_without_a_prompt_and_says_readable(mac):
    mac.hold(SESSION, CANARY, "night")
    _index(SESSION)

    row = _approval_row(keychain_access=lambda: secrets.access(interaction=False))

    assert row.status is doctor.Status.OK
    assert f"readable: {SESSION}" in row.detail
    assert mac.calls == [("read", SESSION, False)]
    assert "canary" not in row.detail


def test_doctor_fails_an_item_needing_approval_and_names_the_allow_command(mac):
    mac.hold(SESSION, CANARY, "installed")
    mac.hold("discogs-token", "token", "night")
    _index(SESSION, "discogs-token")

    row = _approval_row(keychain_access=lambda: secrets.access(interaction=False))

    assert row.status is doctor.Status.FAIL
    assert row.remedy is Remedy.ALLOW_KEYCHAIN_ACCESS
    assert f"needs approval for this program: {SESSION}" in row.detail
    assert "readable: discogs-token" in row.detail
    assert secrets.allow_command() in row.detail
    assert mac.items[SESSION]["allowed"] == {"installed"}


def test_doctor_on_another_backend_asserts_nothing(_isolate_keychain):
    row = _approval_row(keychain_access=lambda: None)

    assert row.status is doctor.Status.INFO and row.detail.startswith("not asserted")


def test_doctor_with_nothing_recorded_is_ok(mac):
    row = _approval_row(keychain_access=lambda: secrets.access(interaction=False))

    assert row.status is doctor.Status.OK and "no credential is recorded" in row.detail


def test_doctor_names_an_item_recorded_here_and_absent_from_the_keychain(mac):
    _index(SESSION)

    row = _approval_row(keychain_access=lambda: secrets.access(interaction=False))

    assert row.status is doctor.Status.INFO
    assert f"absent from the keychain: {SESSION}" in row.detail


# The allow command


def test_allow_on_an_empty_index_says_there_is_nothing_to_allow(mac, monkeypatch):
    monkeypatch.setattr(secrets, "attended", lambda: True)

    envelope = exited(drive(["keychain", "allow"]))

    assert envelope["data"]["checks"] == []
    assert "nothing to allow" in envelope["data"]["summary"]["said"]
    assert mac.calls == []


def test_allow_at_a_terminal_asks_for_every_item_and_prints_no_value(mac, monkeypatch):
    monkeypatch.setattr(secrets, "attended", lambda: True)
    mac.hold(SESSION, CANARY, "installed")
    mac.hold("discogs-token", CANARY, "night")
    _index(SESSION, "discogs-token")

    envelope = exited(drive(["keychain", "allow"]))

    rows = {row["key"]: row for row in envelope["data"]["checks"]}
    assert rows[f"keychain.{SESSION}"]["status"] == "ok"
    assert rows["keychain.discogs-token"]["detail"] == "readable"
    assert mac.items[SESSION]["allowed"] == {"installed", "night"}
    assert envelope["data"]["summary"]["asked"] is True
    assert "canary" not in str(envelope)
    # Once allowed, the unattended read goes through with no prompt.
    monkeypatch.setattr(secrets, "attended", lambda: False)
    assert secrets.get(SESSION) == CANARY


def test_allow_says_a_denied_item(mac, monkeypatch):
    monkeypatch.setattr(secrets, "attended", lambda: True)
    mac.answer = "deny"
    mac.hold(SESSION, CANARY, "installed")
    _index(SESSION)

    envelope = exited(drive(["keychain", "allow"]))

    (row,) = envelope["data"]["checks"]
    assert row["status"] == "fail" and row["detail"] == "denied"


def test_allow_with_nobody_at_a_terminal_asks_nobody(mac):
    mac.hold(SESSION, CANARY, "installed")
    _index(SESSION)

    envelope = exited(drive(["keychain", "allow"]))

    (row,) = envelope["data"]["checks"]
    assert row["detail"] == "needs-approval"
    assert envelope["data"]["summary"]["asked"] is False
    assert mac.calls == [("read", SESSION, False)]
